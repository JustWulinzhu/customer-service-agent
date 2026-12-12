from langgraph.graph import StateGraph, START, END
from app.agent.customer_state import CustomerState
from app.database.mock_data import ORDERS

def query_order_node(state: CustomerState):
    """
    查询订单 Agent
    """
    order_id = state.get("order_id", "")
    order = ORDERS.get(order_id)
    if not order:
        return {
            "order_info": None,
            "eligible": False,
            "eligible_message": "订单不存在，"
        }
    return {
        "order_info": order
    }

def build_order_graph():
    """
    构建订单子图
    包含查询订单节点
    """
    order_graph = StateGraph(CustomerState)
    order_graph.add_node("query_order", query_order_node)
    order_graph.add_edge(START, "query_order")
    order_graph.add_edge("query_order", END)
    return order_graph.compile()

order_subgraph = build_order_graph()