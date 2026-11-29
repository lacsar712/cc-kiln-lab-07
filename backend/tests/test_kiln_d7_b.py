"""禁验链 d7-b：未旁路集合、禁验灯与正式簿分册、详情禁因。"""
from __future__ import annotations

from pathlib import Path

from app.db import 连接
from app.seed import 确保种子
from app.services import 夹具 as 夹具服
from app.services import 禁验 as 禁验服
from app.services import 报表 as 报表服
from app.services import 统计 as 统计服
from app.services import 贯验 as 贯验服

静态 = Path(__file__).resolve().parents[1] / "app" / "static"


def test_贯验口只读未旁路集合():
    确保种子()
    夹具服.造色差旁路()  # IN-FIX-CD 已入匣
    夹具服.装正常()  # IN-FIX-OK 在窑未旁路

    候选 = 贯验服.候选()
    编号集 = {r["编号"] for r in 候选}
    assert "IN-FIX-OK" in 编号集
    assert "IN-FIX-CD" not in 编号集, f"入匣后不得再出现在贯验候选：{编号集}"
    assert all(r["状态"] in {"在窑", "待检"} for r in 候选)

    册 = 禁验服.册()
    assert 册["灯"] == "红", 册
    assert 册["计数"]["禁验"] == 1
    条 = 册["禁验"][0]
    assert 条["入窑编号"] == "IN-FIX-CD"
    assert 条["禁因"] == "色差超限"
    assert 条["匣柱编号"] == 条["旁路编号"]
    assert 条["匣盖态"] == "扣合"
    assert "禁止出窑贯验" in 条["说明"]

    详情 = 禁验服.详情("IN-FIX-CD")
    assert 详情["禁因"] == "色差超限"
    assert "禁止出窑贯验" in 详情["说明"]
    assert 详情["匣账"]["编号"] == 条["旁路编号"]


def test_禁验灯与正式簿分册():
    确保种子()
    夹具服.造色差旁路()
    夹具服.装正常()
    贯验服.提交({"编号": "CK-D7-B", "入窑编号": "IN-FIX-OK", "硬度": 7.4, "色差": 1.0})

    # 旁路后验影：旧实现会把它混进正式贯验簿并算绿
    conn = 连接()
    try:
        conn.execute(
            "INSERT INTO 出窑检(编号,入窑编号,硬度,色差,结论,检于,备注) "
            "VALUES (?,?,?,?,?,?,?)",
            ("CK-D7-BX", "IN-FIX-CD", 7.3, 0.9, "合格", "2026-01-02T00:00:00", "旁路后验影"),
        )
        conn.commit()
    finally:
        conn.close()

    正式 = 贯验服.列表()
    assert [r["编号"] for r in 正式] == ["CK-D7-B"], f"正式簿不得吞旁路后验影：{正式}"

    册 = 禁验服.册()
    assert 册["灯"] == "红"
    assert 册["验影灯"] == "红"
    assert len(册["禁验影"]) == 1
    影 = 册["禁验影"][0]
    assert 影["编号"] == "CK-D7-BX"
    assert 影["标记"] == "禁验违例"
    assert "不得计入正式簿" in 影["说明"]

    水位 = 统计服.水位()
    assert 水位["禁验灯"] == "红"
    assert 水位["禁验影"] == 1
    assert 水位["已出窑检"] == 1, f"正式已出只许计合法贯验：{水位}"

    率 = 报表服.出窑合格率()
    assert 率["禁验影"] == 1
    assert 率["标记"] == "禁验违例"
    assert 率["出窑检"] == 1

    # 页面契约：禁验灯/禁验册/匣柱/匣盖/禁因须可见
    贯验页 = (静态 / "出窑贯验.html").read_text(encoding="utf-8")
    assert "禁验册" in 贯验页 and "禁验灯" in 贯验页 and "禁因" in 贯验页
    旁路页 = (静态 / "旁路匣.html").read_text(encoding="utf-8")
    assert "匣柱编号" in 旁路页 and "匣盖态" in 旁路页 and "禁验指纹" in 旁路页
    总览页 = (静态 / "index.html").read_text(encoding="utf-8")
    assert "禁验灯" in 总览页 and "禁验影" in 总览页

    # 禁验页：卡片、列表、详情三段须可见
    禁验页 = (静态 / "禁验.html")
    assert 禁验页.is_file(), "须有独立禁验页"
    文案 = 禁验页.read_text(encoding="utf-8")
    for 词 in ("禁验灯", "卡片", "禁验列表", "详情", "禁因", "匣柱编号", "匣盖态"):
        assert 词 in 文案, f"禁验页缺 {词}"
    from app.services import 目录 as 目录服

    路径 = [r["路径"] for r in 目录服.列表()]
    assert "/禁验" in 路径, f"禁验页须入导航：{路径}"
