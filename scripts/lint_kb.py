#!/usr/bin/env python3
"""
lint_kb.py - 知识库完整性校验
用法：
  python scripts/lint_kb.py            # 全量检查
  python scripts/lint_kb.py --staged   # 只检查 git 暂存区文件
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
REQUIRED_FRONTMATTER_KEYS = ["id", "type", "module", "object", "status", "updated_at"]
ERRORS = []


def error(msg: str):
    ERRORS.append(msg)
    print(f"  [ERROR] {msg}")


def check_frontmatter(path: Path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        error(f"{path.relative_to(ROOT)}: 缺少 frontmatter（文件开头需要 ---）")
        return
    end = text.find("\n---", 3)
    if end == -1:
        error(f"{path.relative_to(ROOT)}: frontmatter 未正确关闭")
        return
    fm = text[3:end]
    for key in REQUIRED_FRONTMATTER_KEYS:
        if not re.search(rf"^{key}:", fm, re.MULTILINE):
            error(f"{path.relative_to(ROOT)}: frontmatter 缺少字段 `{key}`")


def check_index_links(index_path: Path, doc_files: list[Path]):
    if not index_path.exists():
        print("  [WARN] index.md 不存在，跳过链接检查")
        return
    index_text = index_path.read_text(encoding="utf-8")
    for doc in doc_files:
        rel = doc.relative_to(ROOT).as_posix()
        if rel not in index_text and doc.stem not in index_text:
            error(f"index.md 中未找到 {rel} 的引用")


def get_staged_md_files() -> list[Path]:
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
        cwd=ROOT, capture_output=True, text=True
    )
    files = []
    for line in result.stdout.splitlines():
        p = ROOT / line.strip()
        if p.suffix == ".md" and p.exists():
            files.append(p)
    return files


def get_all_doc_md_files() -> list[Path]:
    files = []
    for folder in ["tables", "procedures", "rules"]:
        files.extend((ROOT / folder).rglob("*.md"))
    return files


def main():
    parser = argparse.ArgumentParser(description="知识库 lint 检查")
    parser.add_argument("--staged", action="store_true", help="只检查 git 暂存区文件")
    args = parser.parse_args()

    if args.staged:
        doc_files = get_staged_md_files()
        print(f"检查暂存区文件（{len(doc_files)} 个）...")
    else:
        doc_files = get_all_doc_md_files()
        print(f"全量检查（{len(doc_files)} 个文档）...")

    for f in doc_files:
        check_frontmatter(f)

    if not args.staged:
        check_index_links(ROOT / "index.md", doc_files)

    if ERRORS:
        print(f"\n共发现 {len(ERRORS)} 个问题，请修复后再提交。")
        sys.exit(1)
    else:
        print("✓ 所有检查通过")


if __name__ == "__main__":
    main()
