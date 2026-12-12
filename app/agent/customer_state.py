from typing import TypedDict, Optional

class CustomerState(TypedDict, total = False):
    # 用户输入的问题
    question: str

    # 业务路由
    intent: str

    # 订单信息
    order_id: str
    order_info: Optional[str]

    # 退款判断
    eligible: bool
    eligible_message: str

    # 最终回复
    final_answer: str
