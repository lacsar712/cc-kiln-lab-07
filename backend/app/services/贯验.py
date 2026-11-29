"""出窑硬度/色差贯验与窑账对拍。

贯验写口只认未旁路集合：入匣快照一旦落库，无论匣账如何回刷都拒回；
正式簿与旁路后验影分册，禁验成败写中文痕。
"""
from __future__ import annotations

from datetime import datetime

from app.db import 写锁, 连接, 初始化库
from app.services import 禁验 as 禁验服
from app.services import 窑规 as 窑规服


def 列表() -> list[dict]:
    """正式贯验簿：不含旁路后验影。"""
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT c.* FROM 出窑检 c "
            "WHERE NOT EXISTS (SELECT 1 FROM 禁验快照 s WHERE s.入窑编号=c.入窑编号) "
            "ORDER BY c.检于 DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 详情(编号: str) -> dict | None:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 出窑检 WHERE 编号=?", (编号,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def 候选() -> list[dict]:
    """贯验口只许读未旁路集合。"""
    return 禁验服.候选()


def 提交(payload: dict) -> dict:
    编号 = str(payload.get("编号") or "").strip()
    入窑编号 = str(payload.get("入窑编号") or "").strip()
    硬度 = float(payload.get("硬度") or 0)
    色差 = float(payload.get("色差") or 0)
    备注 = str(payload.get("备注") or "")
    if not 编号 or not 入窑编号:
        raise ValueError("编号与入窑编号必填")
    初始化库()
    # 门槛读在锁外：窑规是全局门槛，不参与本笔互斥
    硬度门槛 = 窑规服.浮值("最低硬度", 6.5)
    色差上限 = 窑规服.浮值("最高色差", 2.5)
    禁验闸 = 窑规服.整值("旁路后禁贯验", 1) == 1
    try:
        with 写锁() as conn:
            # 锁内复查：快照优先，匣账次之，入窑态最后——回刷也挡得住
            if 禁验闸 and 禁验服.是否禁验(入窑编号, conn):
                raise ValueError(禁验服.拦截报文(入窑编号, conn))
            批 = conn.execute(
                "SELECT * FROM 入窑批 WHERE 编号=?", (入窑编号,)
            ).fetchone()
            if not 批:
                raise ValueError("入窑批不存在")
            if 禁验闸 and conn.execute(
                "SELECT 1 FROM 旁路匣 WHERE 入窑编号=? AND 状态!=?",
                (入窑编号, "已作废"),
            ).fetchone():
                raise ValueError(禁验服.拦截报文(入窑编号, conn))
            if 批["状态"] not in {"在窑", "待检"}:
                raise ValueError(f"入窑批状态不可贯验：{批['状态']}")
            工 = conn.execute(
                "SELECT * FROM 工艺曲线 WHERE 编号=?", (批["工艺编号"],)
            ).fetchone()
            if not 工:
                raise ValueError("工艺缺失")
            硬度门槛 = max(float(工["最低硬度"]), 硬度门槛)
            if 硬度 < 硬度门槛:
                raise ValueError(f"硬度 {硬度} 低于门槛 {硬度门槛}，应入旁路而非强绿")
            if 色差 > 色差上限:
                raise ValueError(f"色差 {色差} 超过上限 {色差上限}，应入旁路")
            if conn.execute("SELECT 1 FROM 出窑检 WHERE 编号=?", (编号,)).fetchone():
                raise ValueError("贯验编号已存在")
            if conn.execute(
                "SELECT 1 FROM 出窑检 WHERE 入窑编号=?", (入窑编号,)
            ).fetchone():
                raise ValueError("该入窑批已贯验，禁重复")
            现 = datetime.now().isoformat(timespec="seconds")
            conn.execute(
                "INSERT INTO 出窑检(编号,入窑编号,硬度,色差,结论,检于,备注) "
                "VALUES (?,?,?,?,?,?,?)",
                (编号, 入窑编号, 硬度, 色差, "合格", 现, 备注),
            )
            conn.execute("UPDATE 入窑批 SET 状态=? WHERE 编号=?", ("已出", 入窑编号))
            conn.execute(
                "UPDATE 坯批 SET 状态=? WHERE 编号=?", ("已出", 批["坯批编号"])
            )
            conn.execute(
                "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
                ("出窑贯验", 编号, f"硬度{硬度}/色差{色差}", 现),
            )
    except ValueError as exc:
        if 禁验服.是否禁验(入窑编号):
            try:
                禁验服.记禁验痕(入窑编号, str(exc), "拦截")
            except Exception:  # noqa: BLE001 - 痕写失败不得掩盖原拒因
                pass
        raise
    return 详情(编号) or {}


def 对拍(入窑编号: str) -> dict:
    """入窑批与出窑检/旁路匣/禁验快照四面联查。"""
    conn = 连接()
    try:
        批 = conn.execute("SELECT * FROM 入窑批 WHERE 编号=?", (入窑编号,)).fetchone()
        if not 批:
            raise ValueError("入窑批不存在")
        检 = conn.execute(
            "SELECT * FROM 出窑检 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone()
        匣 = conn.execute(
            "SELECT * FROM 旁路匣 WHERE 入窑编号=? ORDER BY 入匣于 DESC LIMIT 1",
            (入窑编号,),
        ).fetchone()
        快 = conn.execute(
            "SELECT * FROM 禁验快照 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone()
        禁 = bool(快) or bool(匣)
        影 = bool(快) and bool(检)
        if 影:
            账实 = "禁验违例"
        elif 禁:
            账实 = "旁路"
        elif 检:
            账实 = "已出合格"
        else:
            账实 = "在窑未结"
        return {
            "入窑": dict(批),
            "出窑检": dict(检) if 检 else None,
            "旁路匣": dict(匣) if 匣 else None,
            "禁验": (
                {
                    "禁": True,
                    "禁因": (快["禁因"] if 快 else 匣["原因"]),
                    "指纹": (快["指纹"] if 快 else 匣["禁验指纹"]),
                    "说明": (快["说明"] if 快 else 禁验服.拦截报文(入窑编号)),
                }
                if 禁
                else None
            ),
            "账实": 账实,
        }
    finally:
        conn.close()
