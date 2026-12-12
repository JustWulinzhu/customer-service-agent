import uuid
from app.agent.customer_graph import customer_graph

def chat():
    # 当前 CLI 对话使用一个固定 thread_id
    thread_id = f"customer-{uuid.uuid4()}"

    config = {
        "configurable": {
            "thread_id": thread_id
        },
        "recursion_limit": 10
    }

    print("AI 多智能体客服已启动，输入 exit 退出")

    while True:

        question = input("\n用户：").strip()

        if question.lower() == "exit" or question.lower() == "quit":
            break

        if not question:
            continue

        # invoke 的第一个参数是一个字典，LangGraph 会把它当作图的初始状态，合并进 CustomerState。
        # 关键在于：这个字典的键 "question"，必须和状态类型 CustomerState 里定义的字段名完全一致才行。
        result = customer_graph.invoke(
            {
                "question": question
            },
            config = config
        )

        print("\n客服：")
        print(result.get("final_answer", "暂时无法处理你的问题"))


if __name__ == "__main__":
    chat()