from langgraph.graph import StateGraph, START, END
from app.agent.customer_state import CustomerState
from app.database.mock_data import ORDERS

def check_refund_node(state: CustomerState):
    """
    检查退款资格 Agent：判断订单是否支持退款操作
    """
    order_id = state.get("order_id", "")
    order = ORDERS.get(order_id)

    if not order:
        return  {
            "order_id": order_id,
            "order_info": None,
            "eligible": False,
            "eligible_message": "订单不存在，无法进行退款操作",
        }
    order_status = order.get("status", "")
    # 当前项目的教学模拟规则
    if order_status == "待发货":
        return {
            "order_info": order,
            "eligible": True,
            "eligible_message": "当前订单符合模拟退款资格"
        }

    if order_status == "已发货":
        return {
            "order_info": order,
            "eligible": False,
            "eligible_message": "订单已发货，当前模拟规则不支持直接退款"
        }

    if order_status == "已完成":
        return {
            "order_info": order,
            "eligible": False,
            "eligible_message": "订单已完成，需要走售后规则判断"
        }

    return {
        "order_info": order,
        "eligible": False,
        "eligible_message": "当前订单状态不支持退款"
    }

def build_refund_graph():
    """
    构建退款子图
    """
    graph = StateGraph(CustomerState)
    graph.add_node("check_refund", check_refund_node)
    graph.add_edge(START, "check_refund")
    graph.add_edge("check_refund", END)
    return graph.compile()

refund_subgraph = build_refund_graph()
