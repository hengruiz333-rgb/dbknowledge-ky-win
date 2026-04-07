#!/usr/bin/env python3
"""
new_doc.py - 创建新的知识库文档
用法：python scripts/new_doc.py --type table --name econtract --module 员工管理
"""
import argparse
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent

MODULE_DIRS = {
    "table": {
        "员工": "tables/员工模块",
        "组织": "tables/组织模块",
        "考勤": "tables/考勤模块",
        "薪酬": "tables/薪酬模块",
        "系统": "tables/系统模块",
        "流程": "tables/流程模块",
        "招聘": "tables/招聘模块",
    },
    "procedure": {
        "员工": "procedures/员工管理",
        "考勤": "procedures/考勤管理",
        "薪酬": "procedures/薪酬计算",
        "组织": "procedures/组织管理",
    },
    "rule": {
        "通用": "rules",
    },
}

PREFIX_MODULE_MAP = {
    "table": [
        (["eemployee", "ecd_", "ebg_", "evw_", "econtract", "emp"], "员工"),
        (["ocompany", "odepartment", "ojob", "ocd_"], "组织"),
        (["abalance", "ashift", "acd_"], "考勤"),
        (["skypay", "ccd_", "cpay"], "薪酬"),
    ],
    "procedure": [
        (["esp_", "esp", "efn_"], "员工"),
        (["asp_", "afn_"], "考勤"),
        (["csp_", "cfn_", "skypay"], "薪酬"),
        (["osp_"], "组织"),
    ],
}


def guess_module(doc_type: str, name: str) -> str:
    name_lower = name.lower()
    for prefixes, module in PREFIX_MODULE_MAP.get(doc_type, []):
        if any(name_lower.startswith(p.lower()) for p in prefixes):
            return module
    return list(MODULE_DIRS.get(doc_type, {"通用": "."}).keys())[0]


def load_template(doc_type: str) -> str:
    tpl_map = {
        "table": ROOT / "templates" / "表结构模板.md",
        "procedure": ROOT / "templates" / "存储过程模板.md",
        "rule": ROOT / "templates" / "业务规则模板.md",
    }
    tpl_path = tpl_map.get(doc_type)
    if tpl_path and tpl_path.exists():
        return tpl_path.read_text(encoding="utf-8")
    return f"# {doc_type}: {{name}}\n\n> 待填写\n"


def create_doc(doc_type: str, name: str, module: str | None):
    if module is None:
        module = guess_module(doc_type, name)

    dirs = MODULE_DIRS.get(doc_type, {})
    rel_dir = dirs.get(module, f"{doc_type}s")
    out_dir = ROOT / rel_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    out_path = out_dir / f"{name}.md"
    if out_path.exists():
        print(f"文档已存在：{out_path.relative_to(ROOT)}")
        return

    today = date.today().isoformat()
    content = load_template(doc_type)
    content = (
        content
        .replace("{table_name}", name)
        .replace("{procedure_name}", name)
        .replace("{模块名称}", module)
        .replace("{日期}", today)
        .replace("{中文名称}", name)
    )

    out_path.write_text(content, encoding="utf-8")
    print(f"已创建：{out_path.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description="创建知识库文档")
    parser.add_argument("--type", required=True, choices=["table", "procedure", "rule"], help="文档类型")
    parser.add_argument("--name", required=True, help="对象名称（表名或存储过程名）")
    parser.add_argument("--module", default=None, help="所属模块（可选，自动推断）")
    args = parser.parse_args()

    create_doc(args.type, args.name, args.module)


if __name__ == "__main__":
    main()
