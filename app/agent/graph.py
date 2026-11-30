from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START
from langgraph.prebuilt import ToolNode, tools_condition
from app.config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL
from app.agent.state import AgentState
from app.tools.order_tools import query_order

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
tools = [query_order]

# 将工具绑定到大模型
# bind_tools 只是让模型“知道”有这个工具，模型本身不会执行任何代码
llm_with_tools = llm.bind_tools(tools)

# 定义 Agent 节点（大脑）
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

# 创建一张空白的图，并告诉它：“以后所有流转的数据，都要符合 AgentState 的格式”
builder = StateGraph(AgentState)

# 把上面的 agent_node（大模型思考）挂载到图上的 agent 节点
builder.add_node("agent", agent_node)
# LangGraph 提供的预制节点。这是一个真正的执行器。当流程走到这里时，它会自动提取大模型要求的参数，并真正去执行 query_order 这个 Python 函数
builder.add_node(
    "tools",
    ToolNode(tools)
)

# 设置入口，用户一发起对话，第一步永远先交给 agent 节点（大模型）去思考
builder.add_edge(START, "agent")

# 设置条件路由，tools_condition：这是 LangGraph 内置的一个极其聪明的判断函数。当 agent 节点执行完后，它会检查大模型的回复：
# 情况 A：大模型觉得不需要查订单，直接回答了“你好，有什么可以帮您”，没有触发工具调用。tools_condition 就会将其引导向默认的结束节点（END），流程终止。
# 情况 B：大模型觉得需要查订单，回复了“我要调用 query_order 工具，订单号是123”。tools_condition 就会把流程引导向 tools 节点。
builder.add_conditional_edges(
    "agent",
    tools_condition
)

# 工具执行完成后，返回 Agent
# 当 tools 节点（执行 query_order）查完订单后，拿到了数据库的结果（例如“订单已发货”）。
# 这条边的作用是：把工具的结果作为新的消息，重新送回给 agent 节点（大模型）。
# 大模型拿到“订单已发货”的结果后，整合成客气的语言（例如“亲，您的订单已经发货了哦”），再次输出。此时 tools_condition 检查发现没有工具调用，流程结束。
builder.add_edge("tools", "agent")

# 编译工作流
# 把上面所有零散的拼图（节点、边、路由）打包成一个可运行的 Runnable 对象。
# 你可以用 graph.invoke({"messages": [HumanMessage(content="查一下我的订单")]}) 来唤醒这个智能体。
graph = builder.compile()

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


# 这个 agent -> tools -> agent 的循环（Loop），就是 Agent 和传统的“一次性 RAG 链（Chain）”最大的区别。它能根据工具返回的结果，自我修正、多步推理，直到完全满足用户需求才结束。这也是智能客服能落地的关键架构。