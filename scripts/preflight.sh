#!/usr/bin/env bash
# preflight.sh - 提交前检查脚本
# 用法：bash scripts/preflight.sh

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$SCRIPT_DIR")"

echo "=== 知识库提交前检查 ==="

# 1. 检查 .env 不在暂存区
if git -C "$ROOT" diff --cached --name-only | grep -q "^\.env$"; then
  echo "[ERROR] .env 文件不能提交！请执行 git restore --staged .env"
  exit 1
fi

# 2. 运行 lint（只检查暂存区）
echo "[1/2] 运行 lint 检查..."
python "$SCRIPT_DIR/lint_kb.py" --staged

# 3. 提示 index.md 是否同步
if git -C "$ROOT" diff --cached --name-only | grep -q "\.md$"; then
  if ! git -C "$ROOT" diff --cached --name-only | grep -q "index\.md"; then
    echo "[WARN] 暂存区有 .md 文件变更，但 index.md 未暂存，请确认是否需要更新索引。"
  fi
fi

echo "[2/2] 检查通过 ✓"
echo "可以执行 git commit 了。"
