from langchain.tools import tool
from app.database.mock_data import ORDERS
from app.tools.refund_policy_tools import REFUND_POLICIES


@tool
def check_refund(order_id: str) -> dict:
    """
    根据订单ID检查订单是否符合当前的退款规则
    :param order_id: 订单ID/订单编号
    :return: 检查结果，包含是否可退款、原因和退款条件
    """
    # 去除订单编号前后的空格
    order_id = order_id.strip()

    # 查询订单
    order = ORDERS.get(order_id)

    # 判断订单是否存在
    if not order:
        return {
            "success": False,
            "message": f"订单{order_id}不存在"
        }

    # 根据订单状态匹配退款规则（复用 refund_policy_tools 中的规则，避免重复维护）
    order_status = order["status"]
    policy = REFUND_POLICIES.get(order_status)

    # 判断该订单状态是否有对应的退款规则
    if not policy:
        return {
            "success": False,
            "message": f"暂不支持查询订单状态：{order_status}"
        }

    # 返回检查结果
    return {
        "success": True,
        "order_id": order_id,
        "order_status": order_status,
        "amount": order["amount"],
        "can_refund": policy["can_refund"],
        "description": policy["description"],
        "conditions": policy["conditions"],
        "message": "该订单可以申请退款" if policy["can_refund"] else "该订单当前不支持直接退款"
    }
