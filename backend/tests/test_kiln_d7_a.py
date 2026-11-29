"""禁验链 d7-a：匣柱匣盖同键、禁匣痕、中文拒因。"""
from __future__ import annotations

import pytest

from app.db import 连接
from app.seed import 确保种子
from app.services import 夹具 as 夹具服
from app.services import 旁路 as 旁路服
from app.services import 禁验 as 禁验服
from app.services import 贯验 as 贯验服


def _痕(动作: str) -> list[dict]:
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT * FROM 操作痕 WHERE 动作=? ORDER BY 编号", (动作,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def test_匣柱匣盖同键且留禁匣痕():
    确保种子()
    夹具服.造色差旁路()  # IN-FIX-CD 已入匣
    rows = 旁路服.列表()
    assert rows, "夹具须落一条匣账"
    匣 = rows[0]
    assert 匣["匣柱编号"] == 匣["编号"], f"匣柱须与旁路账册同键：{匣}"
    assert 匣["匣键"] == 匣["编号"], f"匣键须等于账册编号：{匣}"
    assert 匣["匣盖态"] == "扣合", f"匣盖态须落库可对：{匣}"

    快 = 禁验服.快照(匣["入窑编号"])
    assert 快, "入匣须落禁验快照"
    assert 匣["禁验指纹"] == 快["指纹"], "匣账与禁验快照须同指纹"
    assert len(快["指纹"]) >= 8

    禁匣痕 = _痕("禁匣")
    assert 禁匣痕, "入匣须留禁匣痕"
    assert any(快["指纹"] in r["详情"] for r in 禁匣痕), f"禁匣痕须带指纹：{禁匣痕}"
    assert any("禁" in r["详情"] for r in 禁匣痕)

    with pytest.raises(ValueError) as 捕获:
        贯验服.提交({"编号": "CK-D7-A", "入窑编号": 匣["入窑编号"], "硬度": 7.2, "色差": 0.8})
    报文 = str(捕获.value)
    assert "已旁路" in 报文 and "禁" in 报文, f"拒因须写出已旁路中文：{报文}"
    assert 快["原因"] in 报文, f"拒因须写出禁因：{报文}"

    禁验痕 = _痕("禁验")
    assert 禁验痕, "禁验成败须留中文痕"
    assert any("拦截" in r["详情"] and "旁路" in r["详情"] for r in 禁验痕), 禁验痕
