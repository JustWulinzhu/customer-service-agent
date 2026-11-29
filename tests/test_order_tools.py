from app.tools.order_tools import query_order

# 这是 LangChain 工具对象提供的调用方式。
order = query_order.invoke({"order_id": "20261129001"})
print(order)