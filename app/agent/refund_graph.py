import sqlite3
# 导入构建状态图的核心类与起止标记：StateGraph 用于定义节点与边，START 和 END 分别表示工作流的开始与结束。
from langgraph.graph import StateGraph, START, END
# 导入 interrupt 函数，用于在节点执行过程中暂停工作流、向外部抛出审批/交互载荷，并在外部通过 Command(resume=...) 恢复时接收传入的数据。
from langgraph.types import interrupt
from langgraph.checkpoint.sqlite import SqliteSaver
# 导入自定义的状态类型定义 RefundState（通常为 TypedDict），规定工作流共享的状态字段。
from app.agent.refund_state import RefundState
# 导入模拟订单字典 ORDERS
from app.database.mock_data import ORDERS
# 从业务服务层导入三个退款业务函数：创建待审批申请、执行批准退款、执行拒绝退款。
from app.services.refund_service import (
    create_pending_refund,
    approve_refund,
    reject_refund
)

# 定义第一个节点函数 prepare_refund，接收当前图状态 state（类型为 RefundState）
def prepare_refund(state: RefundState):
    """
    第一个节点：
    检查订单和退款资格，创建退款审批
    """
    order_id = state["order_id"]
    request_id = state["request_id"]

    order = ORDERS.get(order_id)
    if not order:
        return {
            "eligible": False,
            "eligible_message": "订单不存在",
            "final_message": "订单不存在，无法创建退款审批"
        }
    if order["status"] != "待发货":
        return {
            "eligible": False,
            "order_status": order["status"],
            "eligible_message": "当前订单状态不符合模拟退款规则",
            "final_message": "当前订单不符合退款资格"
        }

    amount = float(order["amount"])

    # 创建待审批申请
    # 调用业务函数 create_pending_refund，在业务系统中生成一条待人工审批的退款记录
    # 真实的场景应该是从数据库等查询订单信息，创建一个真实的退款申请，这里只是模拟
    create_pending_refund(
        request_id=request_id,
        order_id=order_id,
        amount=amount
    )

    return {
        "order_status": order["status"],
        "amount": amount,
        "eligible": True,
        "eligible_message": "符合当前模拟退款资格"
    }

# 人工审批中断节点
def approval_node(state: RefundState):
    """
    第二个节点：
    暂停工作流，等待人工审批
    """
    # interrupt(...) 里的这个字典是「给人工审批界面看的信息」
    # 等外部用 Command(resume={"approved": True, "reason": "..."}) 恢复。
    # 恢复后，interrupt 的返回值 approval 就是外部 resume 传入的内容，赋值给 approval 变量
    #
    # interrupt 到底怎么工作的 ？？？
    #
    # 关键理解点：这个节点函数会被执行两次。
    #
    # 第 1 次执行（第一次 invoke）
    #   → interrupt({...}) 被调用
    #   → LangGraph 触发了一个特殊信号："我要暂停了"
    #   → 整个图的执行在此处停下，state 存进 SqliteSaver 的 checkpoint
    #   → invoke() 返回给调用方，里面能看到 __interrupt__ 的内容
    #   → ⚠️ 节点函数这次"没有执行完"，下面的 return 都没跑
    #
    # 第 2 次执行（调用方 Command(resume=xxx) 之后）
    #   → LangGraph 从 checkpoint 恢复，把 approval 节点从头再跑一遍
    #   → 又跑到 interrupt({...}) 这一行
    #   → 这次不再暂停，而是直接把 xxx 返回给 approval 这个变量
    #   → 继续执行 return {...}，流程往下走
    approval = interrupt({    # ← 关键！执行到这会"卡住"，等待人工审批
        "type": "refund_approval",
        "title": "退款申请待审批",
        "request_id": state["request_id"],
        "order_id": state["order_id"],
        "order_status": state["order_status"],
        "amount": state["amount"],
        "message": "请审核是否批准本次退款"
    })

    return {
        "approved": approval.get("approved") is True,
        "approval_reason": approval.get("reason", "")
    }

def execute_refund_node(state: RefundState):
    """
    第三个节点：
    审批通过，执行退款操作
    """
    result = approve_refund(
        state["request_id"]
    )

    return {
        "refund_result": result,
        "final_message": (
            f"订单 {state['order_id']} 的模拟退款已执行，"
            f"退款金额为 {state['amount']} 元。"
        )
    }

def reject_refund_node(state: RefundState):
    """
    审批拒绝后，更新退款申请状态。
    """
    result = reject_refund(
        state["request_id"],
        state.get("approval_reason", "")
    )

    return {
        "refund_result": result,
        "final_message": (
            f"订单 {state['order_id']} 的退款申请未获批准。"
        )
    }


def ineligible_node(state: RefundState):
    """退款资格不符合时，结束流程。"""

    # 优先用上游节点已经写好的 final_message（信息更完整），
    # 没有再退回 eligible_message，最后兜一句话，保证任何情况下都不为空
    return {
        "final_message": (
            state.get("final_message")
            or state.get("eligible_message")
            or "当前订单不符合退款资格"
        )
    }

# 1. 条件路由：退款资格检查
def route_after_prepare(state: RefundState):
    if state.get("eligible"):
        return "approval" # 退款资格符合，进入人工审批

    return "ineligible" # 退款资格不符合，结束流程

# 2. 条件路由：人工审批结果
def route_after_approval(state: RefundState):
    if state.get("approved"):
        return "execute" # 审批通过，执行退款操作

    return "reject" # 审批拒绝，更新退款申请状态

# 3. 创建一张空白的StateGraph（流程图），并告诉它：“以后所有流转的数据，都要符合 AgentState 的格式”
builder = StateGraph(RefundState)

# 4. 注册节点
# add_node("名字", 函数) —— 名字是图里节点的唯一标识，函数是节点的逻辑。
builder.add_node("prepare", prepare_refund)
builder.add_node("approval", approval_node)
builder.add_node("execute", execute_refund_node)
builder.add_node("reject", reject_refund_node)
builder.add_node("ineligible", ineligible_node)

# 5. 入口：从 START 直接进 prepare
# 普通边（add_edge）表示「无条件、永远这么走」。START 完事之后一定要去 prepare 节点，没有原因，固定的
builder.add_edge(START, "prepare")

# 6. 资格检查后进行条件路由
# add_conditional_edges 条件边：prepare 结束后按路由结果走
# 下面的流程可以翻译成：prepare 节点完成之后，交给 route_after_prepare(state) 然后返回一个字符串，和第三个参数做对比，匹配上哪个就去哪个节点
builder.add_conditional_edges(
    "prepare",
    route_after_prepare, # 路由函数
    {
        "approval": "approval", # 返回 "approval" 字符串 → 去 approval 节点
        "ineligible": "ineligible" # 返回 "ineligible" 字符串 → 去 ineligible 节点
    }
)

# 7. 人工审批后进行条件路由
# route_after_approval 返回字符串和第三个参数对比，匹配上哪个就去哪个节点执行
builder.add_conditional_edges(
    "approval",
    route_after_approval,
    {
        "execute": "execute",
        "reject": "reject"
    }
)

# 8. 结束节点，三个节点执行完都指向END，意思就是这三个节点任意一个执行完后，流程就结束了
builder.add_edge("execute", END)
builder.add_edge("reject", END)
builder.add_edge("ineligible", END)

# 9. 创建 Checkpointer
conn = sqlite3.connect(
    "refund_checkpoints.sqlite",
    check_same_thread = False
)

checkpointer = SqliteSaver(conn)
checkpointer.setup()

# 10. 编译工作流
# compile 把上面定义的图「编译」成可运行的对象。编译后就能用 refund_graph.invoke 或 refund_graph.stream 运行了。
refund_graph = builder.compile(
    checkpointer = checkpointer
)
