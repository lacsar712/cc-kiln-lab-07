"""窑次日报与釉系汇总。

旁路后验影单列，不得抬合格率，也不得误标合法绿。
"""
from __future__ import annotations

from app.db import 连接, 初始化库


def 釉系汇总() -> list[dict]:
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT 釉系, 状态, COUNT(*) AS 数 FROM 坯批 GROUP BY 釉系, 状态"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 出窑合格率() -> dict:
    初始化库()
    conn = 连接()
    try:
        出 = conn.execute(
            "SELECT COUNT(*) FROM 出窑检 c "
            "WHERE NOT EXISTS (SELECT 1 FROM 禁验快照 s WHERE s.入窑编号=c.入窑编号)"
        ).fetchone()[0]
        影 = conn.execute(
            "SELECT COUNT(*) FROM 出窑检 c "
            "WHERE EXISTS (SELECT 1 FROM 禁验快照 s WHERE s.入窑编号=c.入窑编号)"
        ).fetchone()[0]
        旁 = conn.execute(
            "SELECT COUNT(*) FROM 旁路匣 WHERE 状态!=?",
            ("已作废",),
        ).fetchone()[0]
        总 = 出 + 旁
        if 影:
            标记 = "禁验违例"
        else:
            标记 = "合规"
        return {
            "出窑检": 出,
            "旁路": 旁,
            "禁验影": 影,
            "标记": 标记,
            "分母": 总,
            "合格率": (round(出 / 总, 4) if 总 else None),
        }
    finally:
        conn.close()


def 窑位热度() -> list[dict]:
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT 窑位, COUNT(*) AS 次数 FROM 入窑批 GROUP BY 窑位 ORDER BY 次数 DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 日报() -> dict:
    return {
        "釉系汇总": 釉系汇总(),
        "合格率": 出窑合格率(),
        "窑位热度": 窑位热度(),
    }
