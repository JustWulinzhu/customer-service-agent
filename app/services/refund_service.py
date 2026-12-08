
import sqlite3
from pathlib import Path


DB_PATH = Path("refund_requests.sqlite")


def get_connection():
    return sqlite3.connect(DB_PATH)


def init_refund_db():
    """初始化退款申请表。"""

    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS refund_requests (
                request_id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL,
                amount REAL NOT NULL,
                status TEXT NOT NULL,
                reason TEXT DEFAULT ''
            )
        """)


def create_pending_refund(
    request_id: str,
    order_id: str,
    amount: float
):
    """创建待审批退款申请，request_id 用于幂等控制。"""

    init_refund_db()

    with get_connection() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO refund_requests
            (request_id, order_id, amount, status)
            VALUES (?, ?, ?, 'PENDING')
        """, (request_id, order_id, amount))

        row = conn.execute("""
            SELECT order_id, amount, status
            FROM refund_requests
            WHERE request_id = ?
        """, (request_id,)).fetchone()

        # 防止同一个 request_id 被用于不同订单或金额
        if row is None:
            raise RuntimeError("退款申请创建失败")

        if row[0] != order_id or row[1] != amount:
            raise ValueError("退款申请编号与订单或金额不匹配")


def approve_refund(request_id: str):
    """
    模拟执行退款。

    只有 PENDING 状态才能变成 APPROVED。
    重复调用不会重复执行。
    """

    init_refund_db()

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute("""
            SELECT status
            FROM refund_requests
            WHERE request_id = ?
        """, (request_id,)).fetchone()

        if row is None:
            raise ValueError("退款申请不存在")

        current_status = row[0]

        if current_status == "PENDING":
            conn.execute("""
                UPDATE refund_requests
                SET status = 'APPROVED'
                WHERE request_id = ?
                  AND status = 'PENDING'
            """, (request_id,))

        elif current_status == "APPROVED":
            pass

        else:
            raise ValueError(
                f"当前申请状态不允许退款：{current_status}"
            )

        return {
            "request_id": request_id,
            "status": "APPROVED",
            "message": "模拟退款执行成功"
        }


def reject_refund(request_id: str, reason: str = ""):
    """审批拒绝，不执行退款。"""

    init_refund_db()

    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE refund_requests
            SET status = 'REJECTED',
                reason = ?
            WHERE request_id = ?
              AND status = 'PENDING'
        """, (reason, request_id))

        if cursor.rowcount == 0:
            row = conn.execute("""
                SELECT status
                FROM refund_requests
                WHERE request_id = ?
            """, (request_id,)).fetchone()

            if row is None:
                raise ValueError("退款申请不存在")

            if row[0] != "REJECTED":
                raise ValueError(
                    f"当前申请状态不允许拒绝：{row[0]}"
                )

        return {
            "request_id": request_id,
            "status": "REJECTED",
            "message": "退款申请已拒绝"
        }


def get_refund_request(request_id: str):
    """查询退款申请。"""

    init_refund_db()

    with get_connection() as conn:
        row = conn.execute("""
            SELECT request_id, order_id, amount, status, reason
            FROM refund_requests
            WHERE request_id = ?
        """, (request_id,)).fetchone()

    if row is None:
        return None

    return {
        "request_id": row[0],
        "order_id": row[1],
        "amount": row[2],
        "status": row[3],
        "reason": row[4]
    }
