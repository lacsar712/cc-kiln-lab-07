"""窑火失败测乙（bp-b）：报表把旁路后验影误标合法绿，本支再亮红。"""
from __future__ import annotations

from app.db import 连接
from app.seed import 确保种子
from app.services import 入窑 as 入窑服
from app.services import 坯批 as 坯批服
from app.services import 工艺 as 工艺服
from app.services import 旁路 as 旁路服
from app.services import 报表 as 报表服
from app.services import 贯验 as 贯验服


def test_旁路后验影不得计入合格绿():
    确保种子()
    坯批服.新建({"编号": "BP-BP-B", "釉系": "钧红", "泥料": "紫金土", "件数": 4})
    工艺服.新建(
        {
            "编号": "CRV-BP-B",
            "名称": "测粉饰",
            "峰值温度": 1280,
            "保温分钟": 30,
            "升温斜率": 3.0,
            "最低硬度": 6.8,
        }
    )
    入窑服.装载(
        {
            "编号": "IN-BP-B",
            "坯批编号": "BP-BP-B",
            "工艺编号": "CRV-BP-B",
            "窑位": "窑位-禁B",
            "实测峰值": 1280,
        }
    )
    旁路服.入匣({"编号": "BX-BP-B", "入窑编号": "IN-BP-B", "原因": "色差超限"})

    # 旁路后验影：匣账之外又落了一条出窑检（旧实现来自双写/回刷）
    conn = 连接()
    try:
        conn.execute(
            "INSERT INTO 出窑检(编号,入窑编号,硬度,色差,结论,检于,备注) "
            "VALUES (?,?,?,?,?,?,?)",
            ("CK-BP-B", "IN-BP-B", 7.2, 1.0, "合格", "2026-01-01T00:00:00", "旁路后验影"),
        )
        conn.commit()
    finally:
        conn.close()

    率 = 报表服.出窑合格率()
    assert 率["禁验影"] == 1, f"须数出旁路后验影：{率}"
    assert 率["出窑检"] == 0, f"旁路后验影不得计入合法出窑检：{率}"
    assert 率["标记"] == "禁验违例", f"报表须标禁验违例而非合法绿：{率}"
    assert 率["合格率"] in (None, 0.0), f"旁路后验影不得抬高合格率：{率}"

    对拍 = 贯验服.对拍("IN-BP-B")
    assert 对拍["账实"] == "禁验违例", f"对账须识别双记：{对拍}"
    assert 对拍["禁验"]["禁因"] == "色差超限", f"详情须写出禁因：{对拍}"
