import sqlite3
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START
from langgraph.prebuilt import ToolNode, tools_condition
from app.config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL
from app.agent.state import AgentState
from app.tools.order_tools import query_order
from app.tools.refund_tools import check_refund

# 初始化大模型
llm = ChatOpenAI(
    model = DEEPSEEK_MODEL,
    base_url = DEEPSEEK_BASE_URL,
    api_key = DEEPSEEK_API_KEY,
    temperature = 0,
    timeout = 30, # 单次请求超时时间设为 30 秒
    max_retries = 2, # 失败最多重试2秒
    # 这是一个特殊参数。现在很多新模型（如 DeepSeek-R1）默认会输出很长的“思考过程”。为了保证客服响应速度、节省 Token 且不让用户看到冗长的思考，这里强制关闭了思考模式
    extra_body={"thinking": {"type": "disabled"}}
)

# 注册工具
tools = [
    query_order,
    check_refund
]

# 将工具绑定到大模型
# bind_tools 只是让模型“知道”有这个工具，会把工具的名称、描述、参数格式告诉模型。
# 但模型本身不会执行 Python 函数。真正执行工具的是后面的 ToolNode
llm_with_tools = llm.bind_tools(tools)

# 定义 agent 节点（大脑）
def agent_node(state: AgentState):
    """
    Agent 节点：
    接收当前消息，调用大模型，
    由大模型判断是否需要使用工具。
    """
    # 把当前所有的对话历史发给大模型
    response = llm_with_tools.invoke(state['messages'])
    # 大模型返回的结果（可能是普通文本，也可能是“我要调用工具”的指令）。
    # 由于 AgentState 会自动追加消息，这个 response 会被加进历史记录中
    return {
        "messages": [response],
    }

# 创建一张空白的状态图（流程图），并告诉它：“以后所有流转的数据，都要符合 AgentState 的格式”
builder = StateGraph(AgentState)

# add_node 是什么？add_node(节点名, 函数)：往图里加一个节点
# 在图里注册一个叫 "agent" 的节点，这个节点被执行时，就调用 agent_node 函数。
# 后面你写边的时候，用字符串 "agent" 来指代这个节点。
builder.add_node("agent", agent_node)

# 这里注册一个叫 "tools" 的节点，执行内容是 ToolNode(tools)
#
# ToolNode 是 LangGraph 预制的“工具执行器”。当流程走到 tools 节点时，它会检查上一条大模型消息里有没有 tool_calls
# 如果有的话，找到对应工具，比如 query_order，提取大模型给的参数，真正执行 query_order，把执行结果包装成 ToolMessage，追加到消息历史里
builder.add_node(
    "tools",
    ToolNode(tools)
)

# add_edge 加一条固定边，表示“从 A 做完后一定去 B”
#
# START 是 LangGraph 内置的入口。这句话意思是：
# 用户一发起对话，流程第一步永远进入 "agent" 节点，让大模型先思考
builder.add_edge(START, "agent")

# 这是条件边。意思是：
#
# 当 "agent" 节点执行完后，不要固定去某个节点，而是调用 tools_condition 来判断下一步去哪。
# tools_condition 是 LangGraph 内置函数。它会检查 agent 节点刚返回的消息：
# 如果最后一条 AIMessage 里有 tool_calls，说明大模型想调用工具，tools_condition 返回 "tools"，流程去 "tools" 节点。
# 如果没有 tool_calls，说明大模型已经可以直接回答用户，tools_condition 返回结束标记，流程去 END。
builder.add_conditional_edges(
    "agent",
    tools_condition
)

# 这是一条固定边：
#
# tools 节点执行完后，一定回到 agent 节点。
# 为什么？因为工具执行完只是拿到了原始结果，比如：
# text：订单 123：已发货
# 还需要把这条工具结果作为新消息送回大模型，让大模型整合成客服话术，比如：
# text：亲，您的订单已经发货了哦。
builder.add_edge("tools", "agent")

# 创建 SQLite 数据库连接
conn = sqlite3.connect(
    "agent_checkpoints.sqlite",
    check_same_thread = False
)
# 创建 Checkpointer
checkpointer = SqliteSaver(conn)
# 初始化 Checkpointer 所需的数据表
checkpointer.setup()

# 编译工作流
# 把上面所有零散的拼图（节点、边、路由）打包成一个可运行的 Runnable 对象。
# 你可以用 graph.invoke({"messages": [HumanMessage(content="查一下我的订单")]}) 来唤醒这个智能体。
# 最终得到的 graph 就是我们的 Agent 执行入口
graph = builder.compile(checkpointer = checkpointer)

###      流程图
#       [START]
#          |
#          v
#      +-------+       (大模型觉得要查订单)       +-------+
#      |       | ------------------------------> |       |
#       | agent |                                 | tools |
#       |       | <------------------------------ |       |
#       +-------+       (工具查完把结果塞回来)       +-------+
#           |
#           | (大模型觉得可以直接回答)
#           v
#         [END]
###

###
#用一个完整例子串起来
# 用户说：
# text：查一下我的订单，订单号 123
# 流程：
#
# START -> agent
# agent_node 把消息发给大模型。
# 大模型判断需要工具，返回带 tool_calls 的 AIMessage。
# tools_condition 发现有工具调用，路由到 "tools"。
# ToolNode 执行 query_order(order_id="123")。
# 工具返回 "订单已发货"，作为 ToolMessage 追加到消息历史。
# add_edge("tools", "agent") 让流程回到 agent。
# agent_node 再次调用大模型，这次消息里包含工具结果。
# 大模型生成：“亲，您的订单已经发货了哦。”
# 这次没有 tool_calls，tools_condition 路由到 END，流程结束。

# 这个 agent -> tools -> agent 的循环（Loop），就是 Agent 和传统的“一次性 RAG 链（Chain）”最大的区别。它能根据工具返回的结果，自我修正、多步推理，直到完全满足用户需求才结束。这也是智能客服能落地的关键架构。