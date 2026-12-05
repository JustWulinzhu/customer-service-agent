from langchain.tools import tool

# 为什么返回 dict，而不是直接返回字符串？
# 因为结构化数据更容易让 Agent 理解和使用
# 这里是模拟的退款规则，真实的场景应该从数据库等查询
# 提取成模块级常量，供 refund_tools 等其他模块复用，避免规则写两份，其他模块可以import导入使用
REFUND_POLICIES = {
    "待发货": {
        "can_refund": True,
        "description": "订单尚未发货，可以申请取消订单并退款。",
        "conditions": [
            "订单必须属于当前登录用户",
            "订单尚未发货",
            "订单没有正在处理的退款申请"
        ]
    },
    "已发货": {
        "can_refund": False,
        "description": "订单已经发货，当前模拟业务不支持直接退款。",
        "conditions": [
            "建议先等待收货",
            "收货后按照售后规则申请退款"
        ]
    },
    "已完成": {
        "can_refund": False,
        "description": "订单已经完成，当前模拟业务不支持直接退款。",
        "conditions": [
            "如有质量问题，需要走售后流程",
            "具体退款资格需要根据实际售后政策判断"
        ]
    }
}


@tool
def query_refund_policy(order_status: str) -> dict:
    """
    根据订单状态查询退款规则
    :param order_status: 订单状态，例如 待发货、已发货、已完成等等
    :return: 退款规则
    """
    policy = REFUND_POLICIES.get(order_status)
    if not policy:
        return {
            "success": False,
            "message": f"暂不支持查询订单状态：{order_status}"
        }
    return {
        "success": True,
        "order_status": order_status,
        "policy": policy
    }
