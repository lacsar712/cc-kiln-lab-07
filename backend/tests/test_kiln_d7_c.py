"""禁验链 d7-c：争窑双请求复跑两轮，每轮只许一成。"""
from __future__ import annotations

import threading

from app.seed import 确保种子
from app.services import 入窑 as 入窑服
from app.services import 坯批 as 坯批服
from app.services import 工艺 as 工艺服
from app.services import 旁路 as 旁路服
try:  # 兼容旧树：禁验模块未落地时，探针退回旁路匣旁路核查
    from app.services import 禁验 as 禁验服
except ImportError:  # pragma: no cover - 仅旧树见红用
    禁验服 = None  # type: ignore[assignment]
from app.services import 贯验 as 贯验服


def _备料(tag: str) -> str:
    确保种子()
    坯批服.新建({"编号": f"BP-D7{tag}", "釉系": "青瓷", "泥料": "高岭泥", "件数": 5})
    工艺服.新建(
        {
            "编号": f"CRV-D7{tag}",
            "名称": "复跑争窑",
            "峰值温度": 1240,
            "保温分钟": 40,
            "升温斜率": 2.0,
            "最低硬度": 7.0,
        }
    )
    lid = f"IN-D7{tag}"
    入窑服.装载(
        {
            "编号": lid,
            "坯批编号": f"BP-D7{tag}",
            "工艺编号": f"CRV-D7{tag}",
            "窑位": f"窑位-D7{tag}",
            "实测峰值": 1241,
        }
    )
    return lid


def _争一轮(monkeypatch, tag: str) -> dict:
    lid = _备料(tag)
    已核查 = threading.Event()
    探针模块 = 禁验服 if 禁验服 is not None else 旁路服
    探针函名 = "是否禁验" if 禁验服 is not None else "是否已旁路"
    原是否 = getattr(探针模块, 探针函名)
    原入匣 = 旁路服.入匣
    首查 = {"已": False}

    def 探针是否(入窑编号: str, conn=None) -> bool:
        if 禁验服 is not None:
            结果 = 原是否(入窑编号, conn)
        else:
            结果 = 原是否(入窑编号)
        if not 首查["已"]:
            首查["已"] = True
            已核查.set()
        return 结果

    def 探针入匣(payload: dict) -> dict:
        # 让贯验先完成禁验预检，旁路随后抢写：真争用，非串行假打
        已核查.wait(timeout=5)
        return 原入匣(payload)

    monkeypatch.setattr(探针模块, 探针函名, 探针是否)
    monkeypatch.setattr(旁路服, "入匣", 探针入匣)

    结果: dict[str, str] = {}

    def 打旁路():
        try:
            旁路服.入匣({"编号": f"BX-D7{tag}", "入窑编号": lid, "原因": "裂纹"})
            结果["旁路"] = "成功"
        except Exception as exc:  # noqa: BLE001
            结果["旁路"] = f"拒绝：{exc}"

    def 打贯验():
        try:
            贯验服.提交({"编号": f"CK-D7{tag}", "入窑编号": lid, "硬度": 7.2, "色差": 1.0})
            结果["贯验"] = "成功"
        except Exception as exc:  # noqa: BLE001
            结果["贯验"] = f"拒绝：{exc}"

    线程们 = [threading.Thread(target=打旁路), threading.Thread(target=打贯验)]
    for t in 线程们:
        t.start()
    for t in 线程们:
        t.join(timeout=10)

    成功 = [边 for 边, 值 in 结果.items() if 值 == "成功"]
    assert len(成功) == 1, f"第 {tag} 轮只许一边成功，实得 {结果}"

    # 双账不得互盖：成功边落账，败边不得留影
    if 结果.get("旁路") == "成功":
        assert 禁验服.快照(lid), "旁路成功须落禁验快照"
        assert not [r for r in 贯验服.列表() if r["入窑编号"] == lid], "败边不得落正式贯验"
    else:
        assert 禁验服.快照(lid) is None, "贯验成功时不得落旁路快照"
        assert [r for r in 贯验服.列表() if r["入窑编号"] == lid], "贯验成功须落正式簿"
    return 结果


def test_争窑双请求复跑两轮(monkeypatch):
    assert _争一轮(monkeypatch, "甲")
    assert _争一轮(monkeypatch, "乙")
