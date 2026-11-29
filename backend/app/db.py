"""SQLite 连接与表结构。"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

数据目录 = Path(os.environ.get("数据目录", Path(__file__).resolve().parent.parent / "data"))
夹具目录 = Path(os.environ.get("夹具目录", Path(__file__).resolve().parent.parent.parent / "fixtures"))
库路径 = 数据目录 / "窑火.db"


def 连接() -> sqlite3.Connection:
    数据目录.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(库路径, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


@contextmanager
def 写锁():
    """写口互斥：BEGIN IMMEDIATE 先夺写锁再预检，争窑两路只许一边成。

    调用方须先 初始化库()；锁内只读写同一连接，避免嵌套写库。
    """
    conn = 连接()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS 用户 (
  账号 TEXT PRIMARY KEY,
  密码 TEXT NOT NULL,
  显示名 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 会话 (
  令牌 TEXT PRIMARY KEY,
  账号 TEXT NOT NULL,
  过期于 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 坯批 (
  编号 TEXT PRIMARY KEY,
  釉系 TEXT NOT NULL,
  泥料 TEXT NOT NULL,
  件数 INTEGER NOT NULL,
  状态 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 工艺曲线 (
  编号 TEXT PRIMARY KEY,
  名称 TEXT NOT NULL,
  峰值温度 INTEGER NOT NULL,
  保温分钟 INTEGER NOT NULL,
  升温斜率 REAL NOT NULL,
  最低硬度 REAL NOT NULL,
  状态 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 入窑批 (
  编号 TEXT PRIMARY KEY,
  坯批编号 TEXT NOT NULL,
  工艺编号 TEXT NOT NULL,
  窑位 TEXT NOT NULL,
  装载于 TEXT NOT NULL,
  状态 TEXT NOT NULL,
  实测峰值 INTEGER NOT NULL DEFAULT 0,
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (坯批编号) REFERENCES 坯批(编号),
  FOREIGN KEY (工艺编号) REFERENCES 工艺曲线(编号)
);
CREATE TABLE IF NOT EXISTS 旁路匣 (
  编号 TEXT PRIMARY KEY,
  入窑编号 TEXT NOT NULL,
  原因 TEXT NOT NULL,
  入匣于 TEXT NOT NULL,
  状态 TEXT NOT NULL,
  匣柱编号 TEXT NOT NULL DEFAULT '',
  匣键 TEXT NOT NULL DEFAULT '',
  匣盖态 TEXT NOT NULL DEFAULT '扣合',
  禁验指纹 TEXT NOT NULL DEFAULT '',
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (入窑编号) REFERENCES 入窑批(编号)
);
CREATE TABLE IF NOT EXISTS 禁验快照 (
  入窑编号 TEXT PRIMARY KEY,
  旁路编号 TEXT NOT NULL,
  匣柱编号 TEXT NOT NULL,
  匣键 TEXT NOT NULL,
  匣盖态 TEXT NOT NULL,
  指纹 TEXT NOT NULL,
  禁因 TEXT NOT NULL,
  原因 TEXT NOT NULL,
  落于 TEXT NOT NULL,
  说明 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (入窑编号) REFERENCES 入窑批(编号)
);
CREATE TABLE IF NOT EXISTS 出窑检 (
  编号 TEXT PRIMARY KEY,
  入窑编号 TEXT NOT NULL,
  硬度 REAL NOT NULL,
  色差 REAL NOT NULL,
  结论 TEXT NOT NULL,
  检于 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (入窑编号) REFERENCES 入窑批(编号)
);
CREATE TABLE IF NOT EXISTS 窑规 (
  键 TEXT PRIMARY KEY,
  值 TEXT NOT NULL,
  说明 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 操作痕 (
  编号 INTEGER PRIMARY KEY AUTOINCREMENT,
  动作 TEXT NOT NULL,
  对象 TEXT NOT NULL,
  详情 TEXT NOT NULL,
  发生于 TEXT NOT NULL
);
"""


def 初始化库() -> None:
    conn = 连接()
    try:
        conn.executescript(SCHEMA)
        _迁移(conn)
        _补禁验快照(conn)
        conn.commit()
    finally:
        conn.close()


def _迁移(conn: sqlite3.Connection) -> None:
    """旧库补列：匣柱编号/匣键/匣盖态/禁验指纹。仅在缺列时写。"""
    列 = {r["name"] for r in conn.execute("PRAGMA table_info(旁路匣)").fetchall()}
    补 = {
        "匣柱编号": "TEXT NOT NULL DEFAULT ''",
        "匣键": "TEXT NOT NULL DEFAULT ''",
        "匣盖态": "TEXT NOT NULL DEFAULT '扣合'",
        "禁验指纹": "TEXT NOT NULL DEFAULT ''",
    }
    补过 = False
    for 名, 型 in 补.items():
        if 名 not in 列:
            conn.execute(f"ALTER TABLE 旁路匣 ADD COLUMN {名} {型}")
            补过 = True
    if 补过:
        conn.execute("UPDATE 旁路匣 SET 匣柱编号=编号 WHERE 匣柱编号='' ")
        conn.execute("UPDATE 旁路匣 SET 匣键=编号 WHERE 匣键='' ")
        conn.commit()


def _补禁验快照(conn: sqlite3.Connection) -> None:
    """旧库回填：匣账已有而快照缺失者补落，防升级后被回刷放行。"""
    rows = conn.execute(
        "SELECT b.* FROM 旁路匣 b "
        "WHERE b.状态!=? "
        "AND NOT EXISTS (SELECT 1 FROM 禁验快照 s WHERE s.入窑编号=b.入窑编号)",
        ("已作废",),
    ).fetchall()
    if not rows:
        return
    from app.services import 禁验 as 禁验服

    for r in rows:
        快 = 禁验服.记快照(
            conn, r["编号"], r["入窑编号"], r["原因"], r["匣盖态"] or "扣合"
        )
        conn.execute(
            "UPDATE 旁路匣 SET 匣柱编号=?,匣键=?,禁验指纹=? WHERE 编号=?",
            (r["编号"], r["编号"], 快["指纹"], r["编号"]),
        )
    conn.commit()
