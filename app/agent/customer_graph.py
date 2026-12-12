import re
import sqlite3

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver

from app.agent.customer_state import CustomerState
# order_subgraph / refund_subgraph：这是提前写好的子图（Subgraph）。它们本身也是完整的、编译好的 LangGraph 图，在这里被当成普通节点使用
from app.agent.order_subgraph import order_subgraph
from app.agent.refund_subgraph import refund_subgraph

# CustomerState：定义了整个图共享的“状态（State）”，本质上是一个字典。
def supervisor_node(state: CustomerState):
    """
    总控 Agent：
    识别用户意图，决定调用哪个专业 Agent
    """

    question = state.get("question", "")

    # 提取订单号：本项目模拟订单号为 11 位数字
    match = re.search(r"\b\d{11}\b", question)

    order_id = match.group(0) if match else state.get("order_id", "")

    if not order_id:
        return {
            "intent": "unknown",
            "final_answer": "请提供正确的订单编号。"
        }

    # 教学阶段先用确定性规则路由
    if any(word in question for word in ["退款", "退钱", "退货"]):
        intent = "refund"
    else:
        intent = "order"

    return {
        "intent": intent,
        "order_id": order_id
    }


def route_agent(state: CustomerState):
    """
    根据 Supervisor 节点的判断结果路由到对应的子图或者其他节点
    """

    intent = state.get("intent")

    if intent == "order":
        return "order_agent"

    if intent == "refund":
        return "refund_agent"

    return "finish"

# 前面的子图已经完成了查数据库、判断是否符合退款条件等脏活累活，并把结果存入了 state（比如 order_info 和 eligible_message）
# finish_node 根据 intent 去读取这些结果，拼接成一段格式友好、人类可读的字符串，赋值给 final_answer，准备返回给用户
def finish_node(state: CustomerState):
    """
    汇总专业 Agent 的执行结果
    """

    intent = state.get("intent")

    if intent == "order":
        order = state.get("order_info")

        if not order:
            answer = "没有查询到该订单，请检查订单编号。"
        else:
            answer = (
                f"订单编号：{order['order_id']}\n"
                f"商品名称：{order['product_name']}\n"
                f"订单金额：{order['amount']} 元\n"
                f"订单状态：{order['status']}"
            )

    elif intent == "refund":
        order = state.get("order_info")

        if not order:
            answer = "没有查询到该订单，无法判断退款资格。"
        else:
            answer = (
                f"订单编号：{order['order_id']}\n"
                f"订单状态：{order['status']}\n"
                f"退款判断：{state.get('eligible_message', '')}"
            )

    else:
        answer = state.get("final_answer", "暂时无法识别你的问题。")

    return {
        "final_answer": answer
    }

# 组装图
def build_customer_graph():

    builder = StateGraph(CustomerState)

    # 1. 注册节点
    builder.add_node("supervisor", supervisor_node)

    # 2. 注册两个子图
    # LangGraph 允许将编译好的图（CompiledGraph）作为普通节点直接塞进另一个图里
    builder.add_node("order_agent", order_subgraph)
    builder.add_node("refund_agent", refund_subgraph)

    # 3. 注册最终汇总节点
    builder.add_node("finish", finish_node)

    # 4. 定义执行流程
    builder.add_edge(START, "supervisor")

    # 5. Supervisor 决定调用哪个 Agent
    builder.add_conditional_edges(
        "supervisor",
        route_agent,
        {
            "order_agent": "order_agent",
            "refund_agent": "refund_agent",
            "finish": "finish"
        }
    )

    # 6. 专业 Agent 执行完毕后汇总
    builder.add_edge("order_agent", "finish")
    builder.add_edge("refund_agent", "finish")

    builder.add_edge("finish", END)

    return builder.compile(checkpointer=checkpointer)


# 创建父图 Checkpointer
conn = sqlite3.connect(
    "customer_checkpoints.sqlite",
    check_same_thread = False
)

checkpointer = SqliteSaver(conn)
checkpointer.setup()

# 编译总图
customer_graph = build_customer_graph()