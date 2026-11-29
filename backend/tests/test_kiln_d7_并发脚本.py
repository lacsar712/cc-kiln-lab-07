"""槽四争窑并发脚本：同坑并打，断言只一成；供直接 python 运行复验。

用法：python tests/test_kiln_d7_并发脚本.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _隔离库() -> None:
    d = Path(tempfile.mkdtemp(prefix="kiln-conc-"))
    os.environ["数据目录"] = str(d)
    import app.db as db

    db.数据目录 = d
    db.库路径 = d / "窑火.db"


def 跑一轮(tag: str) -> dict[str, str]:
    from app.seed import 确保种子
    from app.services import 入窑 as 入窑服
    from app.services import 坯批 as 坯批服
    from app.services import 工艺 as 工艺服
    from app.services import 旁路 as 旁路服
    from app.services import 贯验 as 贯验服

    确保种子()
    坯批服.新建({"编号": f"BP-CONC{tag}", "釉系": "青瓷", "泥料": "高岭泥", "件数": 5})
    工艺服.新建(
        {
            "编号": f"CRV-CONC{tag}",
            "名称": "并发同坑",
            "峰值温度": 1240,
            "保温分钟": 40,
            "升温斜率": 2.0,
            "最低硬度": 7.0,
        }
    )
    lid = f"IN-CONC{tag}"
    入窑服.装载(
        {
            "编号": lid,
            "坯批编号": f"BP-CONC{tag}",
            "工艺编号": f"CRV-CONC{tag}",
            "窑位": f"窑位-并{tag}",
            "实测峰值": 1241,
        }
    )

    启动 = threading.Barrier(2)
    结果: dict[str, str] = {}

    def 打旁路():
        try:
            启动.wait(timeout=5)
            旁路服.入匣({"编号": f"BX-CONC{tag}", "入窑编号": lid, "原因": "裂纹"})
            结果["旁路"] = "成功"
        except Exception as exc:  # noqa: BLE001
            结果["旁路"] = f"拒绝：{exc}"

    def 打贯验():
        try:
            启动.wait(timeout=5)
            贯验服.提交({"编号": f"CK-CONC{tag}", "入窑编号": lid, "硬度": 7.2, "色差": 1.0})
            结果["贯验"] = "成功"
        except Exception as exc:  # noqa: BLE001
            结果["贯验"] = f"拒绝：{exc}"

    线程们 = [threading.Thread(target=打旁路), threading.Thread(target=打贯验)]
    for t in 线程们:
        t.start()
    for t in 线程们:
        t.join(timeout=10)
    return 结果


def main() -> int:
    _隔离库()
    失败 = 0
    for tag in ("甲", "乙"):
        结果 = 跑一轮(tag)
        成功 = [边 for 边, 值 in 结果.items() if 值 == "成功"]
        print(f"第 {tag} 轮：{结果}")
        if len(成功) != 1:
            失败 += 1
    return 1 if 失败 else 0


if __name__ == "__main__":
    raise SystemExit(main())
