from typing import TypedDict

class RefundState(TypedDict, total = False):
    # 退款申请编号
    request_id: str

    # 订单信息
    order_id: str
    order_status: str
    amount: float

    # 退款资格

