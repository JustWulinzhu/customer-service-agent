# 生成唯一 ID
import uuid
# Command 是 LangGraph 的专用类型，专门用来"给暂停中的图下指令"。
from langgraph.types import Command
# 我们编译好的那张图
from app.agent.refund_graph import refund_graph


def run_refund_workflow(order_id: str):
    # 1. 生成唯一退款申请编号
    request_id = str(uuid.uuid4())

    # 2. 每笔申请对应一个独立的工作流线程
    thread_id = f"refund-{request_id}"

    config = {
        "configurable": {
            "thread_id": thread_id
        },
        "recursion_limit": 10
    }

    # 3. 提交退款申请，启动工作流
    initial_state = {
        "request_id": request_id,
        "order_id": order_id
    }

    print("\n========== 提交退款申请 ==========")
    print("订单编号：", order_id)
    print("申请编号：", request_id)

    # 第一次 invoke —— 启动工作流
    result = refund_graph.invoke(
        initial_state,
        config = config
    )
    print("refund_graph.invoke 原始返回:", result)

    # 4. 检查是否进入人工审批
    # 如果返回值里面有这个key : __interrupt__，说明工作流暂停了，进入了人工审批阶段
    interrupts = result.get("__interrupt__", [])

    if not interrupts:
        print("\n退款申请未进入人工审批")
        print(result.get("final_message"))
        return

    # 5. 展示待审批信息
    approval_payload = interrupts[0].value

    print("\n========== 等待人工审批 ==========")
    print("申请编号：", approval_payload["request_id"])
    print("订单编号：", approval_payload["order_id"])
    print("订单状态：", approval_payload["order_status"])
    print("退款金额：", approval_payload["amount"])
    print("说明：", approval_payload["message"])

    # 6. 模拟管理员审核
    print("\n========== 管理员审批 ==========")

    decision = input("是否批准退款？(y/n)：").strip().lower()

    approved = decision == "y"

    reason = ""

    if not approved:
        reason = input("请输入拒绝原因：").strip()

    # 7. 使用 Command(resume=...) 恢复工作流
    print("\n正在恢复工作流...")

    # 第二次 invoke —— 恢复工作流
    # 为什么第一个参数变成 Command(...) 了？
    #
    # 第一次调 invoke(initial_state)，意思是"开一个新的流程，初始状态是这个"。
    # 第二次调 invoke(Command(resume=...))，意思是"别开新的，去接着刚才那个流程跑"。Command 是 LangGraph 用来表达"我要对暂停中的流程下指令"的载体。
    final_result = refund_graph.invoke(
        Command(
            # resume 传入的内容，赋值给 interrupt返回的 approval 变量
            resume = {
                "approved": approved,
                "reason": reason
            }
        ),
        config = config
    )

    # 8. 展示最终结果
    print("\n========== 退款处理结果 ==========")
    print(final_result.get("final_message"))

    print("\n退款服务结果：")
    print(final_result.get("refund_result"))


if __name__ == "__main__":

    print("========== AI 智能客服退款审批系统 ==========")

    order_id = input("请输入订单编号：").strip()

    if order_id:
        run_refund_workflow(order_id)
