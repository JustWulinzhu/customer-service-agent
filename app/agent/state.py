from langgraph.graph import MessagesState

# 定义了一个名为 AgentState 的新类，并继承自 MessagesState
# MessagesState 是官方专门为对话类应用（如客服、聊天机器人）预先设计好的一个基础状态类
# 为什么继承：因为对话型 Agent 最基础、最核心的数据就是“聊天记录”。继承 MessagesState 相当于白嫖了官方写好的对话历史管理逻辑
class AgentState(MessagesState):
    """
    AI Agent 的状态定义。

    MessagesState 已经内置 messages 字段，
    用来保存用户消息、AI 消息和工具消息。
    """
    # 表示当前没有新增任何自定义字段
    pass
# 深度剖析：MessagesState 里面到底有什么？
# 虽然你写了 pass，但你的 AgentState 其实已经自带了以下隐藏超能力：
# 内置了 messages 字段：这是一个列表（List），里面存放着对话历史（如 HumanMessage、AIMessage、ToolMessage 等）。
# 自动合并更新（Reducer）：这是最关键的一点！在普通的 Python 字典中，给同一个 key 赋值会覆盖旧值。
# 但 MessagesState 内部使用了 add_messages 函数。这意味着，当 Agent 的某个节点（Node）产生了一条新消息时，它会被自动追加（Append）到 messages 列表的末尾，而不是覆盖之前的聊天记录。

# 以你的“智能客服agent”为例，它的工作流可能是这样的：
#
# 用户输入：“帮我查一下我的订单发货没”。
# 这条输入被包装成 HumanMessage，放入 AgentState 的 messages 列表里。
# 大模型节点读取 AgentState，看到历史记录，决定调用一个“查询订单”的工具。
# 工具节点执行完毕，把结果包装成 ToolMessage，追加到 AgentState 的 messages 里。
# 大模型节点再次读取完整的 AgentState，根据最新的工具结果，生成 AIMessage（回复用户），并追加到列表里。
# 所以，AgentState 就是贯穿整个 Agent 生命周期的“全局记忆中枢”。