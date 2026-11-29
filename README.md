# 窑火台 · cc-kiln-lab

**领域**：其他垂类行业 · **其他**  
**题号前缀**：`kiln-*`  
**端口**：9000  
**登录**：admin / 123456

## 主链（与衡尺盘 / 桥索台正交）

坯批名册 → 温曲线工艺锁定 → 入窑装载 → 裂窑旁路匣 → 出窑硬度贯验 → 禁验 → 窑规

### 旁路后禁贯验（kiln-07）

入匣即落禁验快照（指纹+禁因），匣柱/匣键/匣盖与旁路账册同键；此后回刷匣账也拒回。贯验写口与候选下拉只读未旁路集合，写口以 BEGIN IMMEDIATE 互斥，争窑两路只许一边成；禁验册/禁验影与正式贯验簿分册，报表不把旁路后验影算绿。

离线样本与夹具驱动，**不接真窑 PLC / 真传感器总线**。禁止做成量化回测或跨链锁定换皮。

## 技术栈

- 后端：Flask + Waitress + SQLite
- 前端：多 HTML 真翻页 + 顶栏胶囊（炭灰底朱砂强调）
- 测试：pytest

## 自检

```powershell
python scripts/_baseline_thickness.py cc-kiln-lab
python scripts/_smoke_lab_access.py --dir claude-workspace/cc-kiln-lab
```
