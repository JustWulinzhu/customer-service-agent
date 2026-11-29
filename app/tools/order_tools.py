from langchain.tools import tool
from app.database.mock_data import ORDERS

# Python 的装饰器语法。把普通 Python 函数包装成一个大模型能够识别的工具对象，感觉类似java的注解吧
# 在被 @tool 装饰之后，已经不再是一个普通函数，而是一个 StructuredTool 对象，也就是大模型能够识别的工具对象，所以不能像调用函数那样直接调用它
@tool()
def query_order(order_id: str) -> dict:
    """
    根据订单id/订单编号查询订单详情
    :param order_id: 订单ID/订单编号
    :return: 返回订单的详情，如果查不到返回错误信息
    """
    # 去除订单编号前后的空格
    order_id = order_id.strip()

    # 查询订单
    order = ORDERS.get(order_id)

    # 判断订单是否存在
    if not order:
        return {
            "success": False,
            "message": f"订单{order_id}不存在"
        }

    # 返回订单信息
    return {
        "success": True,
        "data": order
    }