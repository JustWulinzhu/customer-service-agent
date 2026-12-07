from langchain_core.messages import HumanMessage

# 从你自己项目里的 app/agent/graph.py 文件中，导入一个名叫 graph 的变量
# import 机制根本不在意——它只做"在模块里找个叫 graph 的名字，不管他是对象还是方法还是变量都可以import
from app.agent.graph import graph

def chat(question: str):
    """
    与 AI Agent 进行一次对话。
    """
    # print本来就会自动换行，加\n 会多一个空行
    print("\n用户：", question)

    # 1. 初始化 State
    initial_state = {
        "messages": [
            HumanMessage(content = question)
        ]
    }

    # 2. 执行 LangGraph
    result = graph.invoke(
        initial_state,
        # 运行时配置
        # 这是防止 Agent 陷入死循环的保护机制。Agent 常见结构是 "LLM 思考 → 调工具 → 再思考" 的循环（ReAct 模式）。如果 LLM 一直决定调工具而不给最终答案，就会无限循环
        config = {
            "recursion_limit": 10,
            # 这就告诉 LangGraph，这次执行属于 conversation_001 这个会话
            # 当下一次调用使用相同的 thread_id 时，LangGraph 会从 Checkpointer 读取之前保存的状态，再处理新消息。
            # 这样就可以实现对话的连续性。
            "configurable": {
                "thread_id": "conversation_001"
            }
        }
    )

    # 3. 获取最终消息
    final_message = result["messages"][-1]

    print("\nAI：", final_message.content)
    return result


if __name__ == "__main__":
    print("========== AI 智能客服 Agent ==========")
    print("输入 exit 退出\n")

    while True:
        question = input("你：").strip()

        if question.lower() in ["exit", "quit"]:
            print("再见！")
            break

        if not question:
            continue

        try:
            chat(question)
        except Exception as e:
            print("\nAgent 执行失败：", str(e))
