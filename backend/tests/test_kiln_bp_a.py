"""窑火失败测甲（bp-a）：已入匣入窑仍贯验成功，本支先亮红。

复现：入匣后值班回刷匣账（作废）并把入窑态改回待检，再提交贯验。
禁验快照必须与匣账同键留存，回刷不得放行。
"""
from __future__ import annotations

import pytest

from app.db import 连接
from app.seed import 确保种子
from app.services import 入窑 as 入窑服
from app.services import 坯批 as 坯批服
from app.services import 工艺 as 工艺服
from app.services import 旁路 as 旁路服
from app.services import 贯验 as 贯验服


def _备料(tag: str = "A") -> str:
    确保种子()
    坯批服.新建({"编号": f"BP-{tag}", "釉系": "青瓷", "泥料": "高岭泥", "件数": 6})
    工艺服.新建(
        {
            "编号": f"CRV-{tag}",
            "名称": "测禁验",
            "峰值温度": 1240,
            "保温分钟": 40,
            "升温斜率": 2.0,
            "最低硬度": 7.0,
        }
    )
    入窑服.装载(
        {
            "编号": f"IN-{tag}",
            "坯批编号": f"BP-{tag}",
            "工艺编号": f"CRV-{tag}",
            "窑位": f"窑位-禁{tag}",
            "实测峰值": 1241,
        }
    )
    return f"IN-{tag}"


def test_已入匣回刷后仍禁贯验():
    lid = _备料()
    旁路服.入匣({"编号": "BX-BP-A", "入窑编号": lid, "原因": "裂纹"})

    # 值班回刷：匣账被作废，入窑态被改回待检——旧实现据此放行贯验
    conn = 连接()
    try:
        conn.execute("UPDATE 旁路匣 SET 状态=? WHERE 入窑编号=?", ("已作废", lid))
        conn.execute("UPDATE 入窑批 SET 状态=? WHERE 编号=?", ("待检", lid))
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError) as 捕获:
        贯验服.提交({"编号": "CK-BP-A", "入窑编号": lid, "硬度": 7.2, "色差": 1.0})

    报文 = str(捕获.value)
    assert "旁路" in 报文, f"禁验拒因须写出已旁路：{报文}"
    assert "禁" in 报文, f"禁验成败须写出中文：{报文}"
    assert not [r for r in 贯验服.列表() if r["入窑编号"] == lid], "已旁路入窑批不得落贯验"
