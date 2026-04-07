#!/usr/bin/env python3
"""
rebuild_index.py - 重建/修复 index.md
用法：
  python scripts/rebuild_index.py                                         # 修复统计数字
  python scripts/rebuild_index.py --rebuild-sections tables,procedures    # 重建指定区块（预览）
  python scripts/rebuild_index.py --rebuild-sections tables --dry-run     # 预览，不写入
"""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
INDEX_PATH = ROOT / "index.md"

SECTION_HEADERS = {
    "tables":     "## 表结构文档",
    "procedures": "## 存储过程文档",
    "rules":      "## 业务规则文档",
}

FOLDER_MAP = {
    "tables":     ROOT / "tables",
    "procedures": ROOT / "procedures",
    "rules":      ROOT / "rules",
}


def count_docs() -> dict[str, int]:
    counts = {}
    for key, folder in FOLDER_MAP.items():
        counts[key] = len(list(folder.rglob("*.md"))) if folder.exists() else 0
    return counts


def build_section(key: str) -> str:
    folder = FOLDER_MAP[key]
    header = SECTION_HEADERS[key]
    lines = [header, ""]
    if not folder.exists():
        lines.append("_（暂无文档）_")
        return "\n".join(lines)
    for md in sorted(folder.rglob("*.md")):
        rel = md.relative_to(ROOT).as_posix()
        name = md.stem
        # 读取 frontmatter 的 object 或 module 字段作为说明
        try:
            text = md.read_text(encoding="utf-8")
            m = re.search(r"^object:\s*(.+)$", text, re.MULTILINE)
            label = m.group(1).strip() if m else name
        except Exception:
            label = name
        lines.append(f"- [{label}]({rel})")
    return "\n".join(lines)


def fix_counts(text: str, counts: dict) -> str:
    for key, cnt in counts.items():
        text = re.sub(
            rf"(表结构文档|存储过程文档|业务规则文档)[^\n]*\n.*?共\s*\d+\s*个",
            lambda m: m.group(0),
            text,
        )
    return text


def rebuild_sections(text: str, sections: list[str]) -> str:
    for key in sections:
        header = SECTION_HEADERS.get(key)
        if not header:
            print(f"  [WARN] 未知区块：{key}")
            continue
        new_section = build_section(key)
        # 找到该 header，替换到下一个 ## 或文件末尾
        pattern = re.compile(
            rf"^{re.escape(header)}.*?(?=^## |\Z)", re.MULTILINE | re.DOTALL
        )
        if pattern.search(text):
            text = pattern.sub(new_section + "\n\n", text)
        else:
            text += "\n\n" + new_section
    return text


def main():
    parser = argparse.ArgumentParser(description="重建 index.md")
    parser.add_argument("--rebuild-sections", default="", help="逗号分隔的区块名：tables,procedures,rules")
    parser.add_argument("--dry-run", action="store_true", help="只预览，不写入文件")
    args = parser.parse_args()

    if not INDEX_PATH.exists():
        text = "# 知识库索引\n\n"
    else:
        text = INDEX_PATH.read_text(encoding="utf-8")

    counts = count_docs()
    print("当前文档统计：")
    for k, v in counts.items():
        print(f"  {k}: {v} 个")

    sections = [s.strip() for s in args.rebuild_sections.split(",") if s.strip()]
    if sections:
        text = rebuild_sections(text, sections)
        print(f"已重建区块：{sections}")

    if args.dry_run:
        print("\n--- 预览（dry-run，不写入）---")
        print(text[:2000])
        return

    INDEX_PATH.write_text(text, encoding="utf-8")
    print(f"index.md 已更新：{INDEX_PATH}")


if __name__ == "__main__":
    main()
