"""裂窑旁路匣：色差/裂纹/峰值异常入匣，禁再贯验。

入匣即写禁验快照（旁路后禁贯验），匣柱/匣盖与旁路账册同键；
写下即分册，写入后不可被回刷抹掉。
"""
from __future__ import annotations

from datetime import datetime

from app.db import 写锁, 连接, 初始化库
from app.services import 禁验 as 禁验服
from app.services import 窑规 as 窑规服


def 列表() -> list[dict]:
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute("SELECT * FROM 旁路匣 ORDER BY 入匣于 DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 详情(编号: str) -> dict | None:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 旁路匣 WHERE 编号=?", (编号,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def 入匣(payload: dict) -> dict:
    编号 = str(payload.get("编号") or "").strip()
    入窑编号 = str(payload.get("入窑编号") or "").strip()
    原因 = str(payload.get("原因") or "").strip()
    备注 = str(payload.get("备注") or "")
    if not 编号 or not 入窑编号 or not 原因:
        raise ValueError("编号入窑原因必填")
    初始化库()
    with 写锁() as conn:
        批 = conn.execute(
            "SELECT * FROM 入窑批 WHERE 编号=?", (入窑编号,)
        ).fetchone()
        if not 批:
            raise ValueError("入窑批不存在")
        if 批["状态"] in {"旁路", "已出"}:
            raise ValueError(f"入窑批状态不可再入匣：{批['状态']}")
        if conn.execute("SELECT 1 FROM 出窑检 WHERE 入窑编号=?", (入窑编号,)).fetchone():
            raise ValueError("该入窑批已贯验，不可再入匣")
        if conn.execute("SELECT 1 FROM 旁路匣 WHERE 编号=?", (编号,)).fetchone():
            raise ValueError("旁路编号已存在")
        if conn.execute(
            "SELECT 1 FROM 旁路匣 WHERE 入窑编号=? AND 状态!=?", (入窑编号, "已作废")
        ).fetchone():
            raise ValueError("该入窑批已在旁路匣册")
        现 = datetime.now().isoformat(timespec="seconds")
        快 = 禁验服.记快照(conn, 编号, 入窑编号, 原因)
        conn.execute(
            "INSERT INTO 旁路匣"
            "(编号,入窑编号,原因,入匣于,状态,匣柱编号,匣键,匣盖态,禁验指纹,备注) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (编号, 入窑编号, 原因, 现, "待处置", 编号, 编号, "扣合", 快["指纹"], 备注),
        )
        conn.execute("UPDATE 入窑批 SET 状态=? WHERE 编号=?", ("旁路", 入窑编号))
        conn.execute(
            "UPDATE 坯批 SET 状态=? WHERE 编号=?", ("旁路", 批["坯批编号"])
        )
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("旁路入匣", 编号, f"{原因}｜禁匣指纹 {快['指纹']}", 现),
        )
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("禁匣", 入窑编号, f"禁验指纹 {快['指纹']}｜禁因 {原因}｜匣柱 {编号}", 现),
        )
    return 详情(编号) or {}


def 是否已旁路(入窑编号: str, conn=None) -> bool:
    if 禁验服.是否禁验(入窑编号, conn):
        return True
    if conn is not None:
        row = conn.execute(
            "SELECT 1 FROM 旁路匣 WHERE 入窑编号=? AND 状态!=?",
            (入窑编号, "已作废"),
        ).fetchone()
        return bool(row)
    conn = 连接()
    try:
        row = conn.execute(
            "SELECT 1 FROM 旁路匣 WHERE 入窑编号=? AND 状态!=?",
            (入窑编号, "已作废"),
        ).fetchone()
        return bool(row)
    finally:
        conn.close()


def 断言可贯验(入窑编号: str, conn=None) -> None:
    if 窑规服.整值("旁路后禁贯验", 1) == 1 and 是否已旁路(入窑编号, conn):
        raise ValueError(禁验服.拦截报文(入窑编号, conn))
