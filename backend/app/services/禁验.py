"""旁路后禁贯验：窑火快照表持禁验指纹，拒回刷，下游只读未旁路集合。

工程形态选甲：禁验指纹落 禁验快照，入匣即写；此后无论匣账如何回刷，
贯验写口都以快照为准拒回，读口只取未旁路集合。匣柱编号/匣盖态与
旁路匣账册同键，可对查。
"""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime

from app.db import 连接, 初始化库

说明 = "已旁路：已入旁路匣，禁止出窑贯验"
影说明 = "旁路后验影，不得计入正式簿"


def 指纹(旁路编号: str, 入窑编号: str, 原因: str) -> str:
    raw = f"{旁路编号}|{入窑编号}|{原因}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def 记快照(
    conn: sqlite3.Connection,
    旁路编号: str,
    入窑编号: str,
    原因: str,
    匣盖态: str = "扣合",
) -> dict:
    印 = 指纹(旁路编号, 入窑编号, 原因)
    说明文 = f"{说明}（禁因：{原因}）"
    现 = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO 禁验快照"
        "(入窑编号,旁路编号,匣柱编号,匣键,匣盖态,指纹,禁因,原因,落于,说明) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (入窑编号, 旁路编号, 旁路编号, 旁路编号, 匣盖态, 印, 原因, 原因, 现, 说明文),
    )
    return {"指纹": 印, "说明": 说明文, "落于": 现}


def 快照(入窑编号: str, conn: sqlite3.Connection | None = None) -> dict | None:
    own = conn is None
    if own:
        初始化库()
        conn = 连接()
    try:
        row = conn.execute(
            "SELECT * FROM 禁验快照 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        if own:
            conn.close()


def 是否禁验(入窑编号: str, conn: sqlite3.Connection | None = None) -> bool:
    return 快照(入窑编号, conn) is not None


def 禁因(入窑编号: str, conn: sqlite3.Connection | None = None) -> str:
    if conn is not None:
        快 = 快照(入窑编号, conn)
        if 快:
            return 快["禁因"]
        row = conn.execute(
            "SELECT 原因 FROM 旁路匣 WHERE 入窑编号=? ORDER BY 入匣于 DESC LIMIT 1",
            (入窑编号,),
        ).fetchone()
        return row["原因"] if row else ""
    快 = 快照(入窑编号)
    if 快:
        return 快["禁因"]
    初始化库()
    conn = 连接()
    try:
        row = conn.execute(
            "SELECT 原因 FROM 旁路匣 WHERE 入窑编号=? ORDER BY 入匣于 DESC LIMIT 1",
            (入窑编号,),
        ).fetchone()
        return row["原因"] if row else ""
    finally:
        conn.close()


def 拦截报文(入窑编号: str, conn: sqlite3.Connection | None = None) -> str:
    return f"{说明}（禁因：{禁因(入窑编号, conn) or '未记'}）"


def 记禁验痕(入窑编号: str, 报文: str, 结果: str = "拦截") -> None:
    现 = datetime.now().isoformat(timespec="seconds")
    conn = 连接()
    try:
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("禁验", 入窑编号, f"{结果}：{报文}", 现),
        )
        conn.commit()
    finally:
        conn.close()


def 候选() -> list[dict]:
    """贯验口只许读未旁路集合：在窑/待检且无禁验快照、无匣账、无出窑检。"""
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT y.* FROM 入窑批 y "
            "WHERE y.状态 IN ('在窑','待检') "
            "AND NOT EXISTS (SELECT 1 FROM 禁验快照 s WHERE s.入窑编号=y.编号) "
            "AND NOT EXISTS ("
            "  SELECT 1 FROM 旁路匣 b WHERE b.入窑编号=y.编号 AND b.状态!='已作废'"
            ") "
            "AND NOT EXISTS (SELECT 1 FROM 出窑检 c WHERE c.入窑编号=y.编号) "
            "ORDER BY y.装载于 DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 册() -> dict:
    """禁验灯与正式贯验簿分册。"""
    初始化库()
    conn = 连接()
    try:
        禁 = conn.execute(
            "SELECT s.*, b.状态 AS 匣状态 FROM 禁验快照 s "
            "LEFT JOIN 旁路匣 b ON b.编号=s.旁路编号 ORDER BY s.落于 DESC"
        ).fetchall()
        影 = conn.execute(
            "SELECT c.*, s.禁因 AS 禁因 FROM 出窑检 c "
            "JOIN 禁验快照 s ON s.入窑编号=c.入窑编号 ORDER BY c.检于 DESC"
        ).fetchall()
        正式 = conn.execute(
            "SELECT COUNT(*) FROM 出窑检 c "
            "WHERE NOT EXISTS (SELECT 1 FROM 禁验快照 s WHERE s.入窑编号=c.入窑编号)"
        ).fetchone()[0]
        禁验列 = [
            {
                "入窑编号": r["入窑编号"],
                "旁路编号": r["旁路编号"],
                "匣柱编号": r["匣柱编号"],
                "匣键": r["匣键"],
                "匣盖态": r["匣盖态"],
                "指纹": r["指纹"],
                "禁因": r["禁因"],
                "原因": r["原因"],
                "落于": r["落于"],
                "说明": r["说明"],
                "匣状态": r["匣状态"],
            }
            for r in 禁
        ]
        影列 = [
            {
                "编号": r["编号"],
                "入窑编号": r["入窑编号"],
                "硬度": r["硬度"],
                "色差": r["色差"],
                "结论": r["结论"],
                "检于": r["检于"],
                "禁因": r["禁因"],
                "标记": "禁验违例",
                "说明": 影说明,
            }
            for r in 影
        ]
        return {
            "灯": "红" if 禁验列 else "绿",
            "验影灯": "红" if 影列 else "绿",
            "计数": {"禁验": len(禁验列), "禁验影": len(影列), "正式贯验": int(正式)},
            "禁验": 禁验列,
            "禁验影": 影列,
        }
    finally:
        conn.close()


def 详情(入窑编号: str) -> dict:
    初始化库()
    conn = 连接()
    try:
        快 = conn.execute(
            "SELECT * FROM 禁验快照 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone()
        匣 = conn.execute(
            "SELECT * FROM 旁路匣 WHERE 入窑编号=? ORDER BY 入匣于 DESC LIMIT 1",
            (入窑编号,),
        ).fetchone()
        检 = conn.execute(
            "SELECT * FROM 出窑检 WHERE 入窑编号=? ORDER BY 检于 DESC LIMIT 1",
            (入窑编号,),
        ).fetchone()
        if not 快 and not 匣:
            raise ValueError("该入窑批未入旁路匣")
        禁因文 = (快["禁因"] if 快 else 匣["原因"])
        return {
            "入窑编号": 入窑编号,
            "禁验": bool(快) or bool(匣),
            "禁因": 禁因文,
            "指纹": 快["指纹"] if 快 else (匣["禁验指纹"] if 匣 else ""),
            "说明": (快["说明"] if 快 else f"{说明}（禁因：{禁因文}）"),
            "匣账": dict(匣) if 匣 else None,
            "快照": dict(快) if 快 else None,
            "出窑检": dict(检) if 检 else None,
        }
    finally:
        conn.close()
