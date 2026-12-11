from typing import TypedDict

# 这段代码定义了退款工作流的状态结构（State Schema），是整个 LangGraph 工作流的「数据容器」
# total = False：这是本段代码最关键的参数。它的含义是——所有字段都是「可选的」，不是必填字段
class RefundState(TypedDict, total = False):
    # 退款申请编号
    request_id: str

    # 订单信息
    order_id: str
    order_status: str
    amount: float

    # 退款资格
    eligible: bool # 是否符合退款资格
    eligible_message: str # 退款资格说明

    # 人工审批结果
    approved: bool
    approval_reason: str

    # 最终执行结果
    refund_result: dict
    final_message: str
