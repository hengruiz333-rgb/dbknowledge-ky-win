"""
web/server.py - EHR Knowledge Copilot 后端服务
提供 /chat 和 /search 接口，对接 Claude API + 本地数据库

启动方式：
  cd web
  python server.py
  或：uvicorn server:app --host 0.0.0.0 --port 8000 --reload
"""
import os
import sys
import json
import pathlib
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
import re
import anthropic
from dotenv import load_dotenv

load_dotenv()

# ── 强制 UTF-8 输出（Windows 终端乱码修复）
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")


def _load_claude_settings() -> dict:
    """从 ~/.claude/settings.json 读取 env 配置并注入 os.environ"""
    settings_path = pathlib.Path.home() / ".claude" / "settings.json"
    if not settings_path.exists():
        return {}
    try:
        data = json.loads(settings_path.read_text(encoding="utf-8"))
        env_vars = data.get("env", {})
        for k, v in env_vars.items():
            if k not in os.environ or not os.environ[k]:
                os.environ[k] = str(v)
        return env_vars
    except Exception as e:
        print(f"[警告] 读取 ~/.claude/settings.json 失败：{e}")
        return {}


_load_claude_settings()

app = FastAPI(title="EHR Knowledge Copilot API")

# ── CORS（允许前端本地文件或同源访问）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 路径配置
WEB_DIR = pathlib.Path(__file__).parent
ROOT_DIR = WEB_DIR.parent
DATA_DIR = WEB_DIR / "data"
PROJECTS_FILE = DATA_DIR / "projects.json"
MISS_LOG_FILE = DATA_DIR / "knowledge_miss_log.jsonl"


def _log_knowledge_miss(query: str, fallback_result: str, session_id: str = "") -> None:
    """记录知识库未命中的查询，写入 data/knowledge_miss_log.jsonl"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "session_id": session_id,
        "query": query,
        "fallback_result_preview": fallback_result[:300] if fallback_result else "",
    }
    try:
        with open(MISS_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _mask_password(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 2:
        return "*" * len(value)
    return value[0] + ("*" * (len(value) - 2)) + value[-1]


def _ensure_projects_store() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not PROJECTS_FILE.exists():
        PROJECTS_FILE.write_text(
            json.dumps({"active_project_id": None, "projects": []}, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )


def _load_projects_store() -> dict:
    _ensure_projects_store()
    try:
        return json.loads(PROJECTS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"active_project_id": None, "projects": []}


def _save_projects_store(data: dict) -> None:
    _ensure_projects_store()
    PROJECTS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _sanitize_project(project: dict, include_password: bool = False) -> dict:
    item = dict(project)
    if not include_password:
        item["db_password"] = _mask_password(item.get("db_password", ""))
    return item


def _get_active_project() -> Optional[dict]:
    store = _load_projects_store()
    active_id = store.get("active_project_id")
    for project in store.get("projects", []):
        if project.get("id") == active_id:
            return project
    return None


def _get_active_db_config() -> Optional[dict]:
    project = _get_active_project()
    if not project:
        return None
    return {
        "db_type": project.get("db_type", "sqlserver"),
        "db_host": project.get("db_host", ""),
        "db_port": project.get("db_port", ""),
        "db_name": project.get("db_name", ""),
        "db_user": project.get("db_user", ""),
        "db_password": project.get("db_password", ""),
    }


# ── 知识库索引加载
def load_knowledge_index() -> list[dict]:
    """读取 index.md，解析为知识条目列表"""
    index_path = ROOT_DIR / "index.md"
    if not index_path.exists():
        return []
    items = []
    current_category = "未分类"
    current_group = "未分组"
    import re
    for line in index_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            current_category = line.lstrip("#").strip()
        elif line.startswith("### "):
            current_group = line.lstrip("#").strip()
        match = re.search(r"\|\s*([^|]+)\s*\|\s*([^|]+)\s*\|\s*\[([^\]]+)\]\(([^)]+)\)\s*\|", line)
        if match:
            items.append({
                "name": match.group(1).strip(),
                "desc": match.group(2).strip(),
                "link_text": match.group(3).strip(),
                "path": match.group(4).strip(),
                "category": current_category,
                "group": current_group,
            })
    return items


def read_doc_content(rel_path: str) -> str:
    """读取知识库文档内容（最多取前 3000 字符作为上下文）"""
    try:
        doc_path = ROOT_DIR / rel_path
        if doc_path.exists() and doc_path.suffix == ".md":
            return doc_path.read_text(encoding="utf-8")[:3000]
    except Exception:
        pass
    return ""


# ── 系统 Prompt
SYSTEM_PROMPT = """你是 EHR 数据库知识库助手，专门帮助 实施 同学理解企业 EHR 系统中的数据库表、存储过程和业务规则。

## 基本要求
1. 语言通俗易懂，面向 实施 同学，回答的时候可以适当使用SQL语言，专业术语需做通俗解释
2. 使用 Markdown 格式，`##` / `###` 做层级标题，条理清晰
3. 对于不确定的内容，诚实说明，不要编造

## 模块归属（前缀识别）
- 存储过程：`eSP_/esp_/eFN_` → 员工管理 | `aSP_/asp_/aFN_` → 考勤管理 | `cSP_/cFN_/skyPay` → 薪酬计算 | `oSP_` → 组织管理
- 表：`eemployee/ecd_/ebg_` → 员工模块 | `ocompany/odepartment/ojob` → 组织模块 | `abalance/ashift/aplan_/acd_` → 考勤模块 | `skypay/ccd_` → 薪酬模块

## 解读存储过程时，必须按以下8大模块组织回答

| 序号 | 模块 | 内容 |
|------|------|------|
| 一 | 功能概述 | 一句话说明功能用途 |
| 二 | 计算方案/业务模式 | 支持哪几种模式，各自的适用场景和计算逻辑 |
| 三 | 使用前提 | 使用该功能需要满足的条件 |
| 四 | 核算内容详解 | 逐项解释每个计算项（公式+举例+对照表） |
| 五 | 核算流程 | 用 ASCII 字符画流程图展示整体步骤 |
| 六 | 结果字段说明 | 核算完成后会更新哪些字段 |
| 七 | 常见问题 | Q&A 形式解答典型疑问 |
| 八 | 版本更新记录 | 历史变更说明 |

## 写作技巧（必须遵守）
- **公式用文字+符号**：如 `绩效奖金 = 绩效基数 × 出勤系数 × 绩效系数`
- **必须配举例**：如"假设员工当月应出勤176小时，请了16小时事假"
- **对照表说明规则**：如工龄与病假系数对照表
- **流程图可视化**：用 ASCII 字符画流程图
- **重要提醒用引用块**：`> ⚠️ **关键规则**：...`
- **Q&A 解答疑惑**：`Q1：为什么出勤系数会大于100%？`

## 上下文使用规则
- 如果提供了相关知识库文档内容，优先基于文档内容作答
- 如果提供了数据库实时查询结果（表结构或存储过程代码），请结合这些数据深入分析，不要只是列字段，要说明每个字段的**业务用途**
- 解读存储过程时，说明其所属模块（根据前缀判断）和在系统中的作用"""


def _extract_table_or_proc(question: str) -> dict:
    """从问题中提取可能的表名或存储过程名"""
    # 常见 EHR 前缀模式
    pattern = r'\b([aeocsk][A-Z_][A-Za-z0-9_]{2,}|[a-z]{1,4}[A-Z_][A-Za-z0-9_]{2,}|sky[A-Za-z0-9_]+|aplan_[a-z_]+|eemployee[a-z_]*)\b'
    names = re.findall(pattern, question)
    # 去重保序
    seen = set()
    unique = []
    for n in names:
        if n.lower() not in seen:
            seen.add(n.lower())
            unique.append(n)
    return unique[:3]  # 最多取 3 个


def _query_db_context(names: list) -> str:
    """根据名称列表尝试查询数据库，返回上下文字符串"""
    if not names:
        return ""
    try:
        from scripts.db_helper import get_table_columns, get_field_translations, get_procedure_code
    except ImportError:
        return ""

    db_config = _get_active_db_config()
    parts = []
    for name in names:
        try:
            code = get_procedure_code(name, db_config=db_config)
            if code and len(code) > 50:
                parts.append(f"**存储过程 `{name}` 代码片段：**\n```sql\n{code[:2000]}\n```")
                continue
        except Exception:
            pass

        try:
            cols = get_table_columns(name, db_config=db_config)
            if cols:
                translations = {}
                try:
                    translations = get_field_translations(name, db_config=db_config)
                except Exception:
                    pass
                lines = ["| 字段名 | 类型 | 可空 | 业务含义 |", "|--------|------|------|----------|"]
                for col in cols[:30]:
                    col_name = col[0]
                    col_type = col[1]
                    nullable = col[5] if len(col) > 5 else ""
                    title = translations.get(col_name, "")
                    lines.append(f"| {col_name} | {col_type} | {nullable} | {title} |")
                parts.append(f"**表 `{name}` 结构（实时查询）：**\n\n" + "\n".join(lines))
        except Exception:
            pass

    return "\n\n".join(parts)


def _extract_text_reply(response) -> str:
    for block in getattr(response, 'content', []):
        if hasattr(block, 'type') and block.type == 'text' and getattr(block, 'text', '').strip():
            return block.text
    return ""


def _sse_chunk(event_type: str, data: dict) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


# ── 请求/响应模型
class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]
    model: Optional[str] = None
    searchContext: Optional[list[dict]] = None


class SearchRequest(BaseModel):
    query: str
    model: Optional[str] = None


def _build_rag_response(req: ChatRequest, client, model: str) -> dict:
    # 构建上下文：优先用知识库文档，没有则尝试实时查数据库
    system = SYSTEM_PROMPT
    context_parts = []

    # 1. 知识库文档上下文
    if req.searchContext:
        for item in req.searchContext[:3]:
            doc_content = read_doc_content(item.get("path", ""))
            if doc_content:
                context_parts.append(
                    f"### {item.get('name', '')}（{item.get('path', '')}）\n\n{doc_content}"
                )

    # 2. 若知识库没有命中，从最新一条用户消息中提取表名/存储过程名，实时查数据库
    if not context_parts:
        last_user_msg = ""
        for m in reversed(req.messages):
            if m.role == "user" and m.content.strip():
                last_user_msg = m.content
                break
        if last_user_msg:
            names = _extract_table_or_proc(last_user_msg)
            db_context = _query_db_context(names)
            if db_context:
                context_parts.append(db_context)

    if context_parts:
        system += "\n\n---\n\n## 参考数据\n\n" + "\n\n".join(context_parts)

    messages = [
        {"role": m.role, "content": m.content}
        for m in req.messages
        if m.role in ("user", "assistant") and m.content.strip()
    ]
    if not messages:
        raise HTTPException(status_code=400, detail="消息列表为空")

    response = client.messages.create(
        model=model,
        max_tokens=2048,
        system=system,
        messages=messages,
    )
    reply = _extract_text_reply(response) or "（无返回内容）"
    return {"reply": reply}


class ProjectPayload(BaseModel):
    id: Optional[str] = None
    name: str
    db_type: str = "sqlserver"
    db_host: str
    db_port: str
    db_name: str
    db_user: str
    db_password: str


class TestConnectionPayload(BaseModel):
    db_type: str = "sqlserver"
    db_host: str
    db_port: str
    db_name: str
    db_user: str
    db_password: str


# ── /api/projects 接口
@app.get("/api/projects")
async def get_projects():
    store = _load_projects_store()
    return {
        "active_project_id": store.get("active_project_id"),
        "projects": [_sanitize_project(p) for p in store.get("projects", [])]
    }


@app.post("/api/projects")
async def create_project(payload: ProjectPayload):
    store = _load_projects_store()
    project_id = (payload.id or payload.name).strip().lower().replace(" ", "-")
    if any(p.get("id") == project_id for p in store.get("projects", [])):
        raise HTTPException(status_code=400, detail="项目 ID 已存在")
    now = datetime.now().isoformat(timespec="seconds")
    project = {
        "id": project_id,
        "name": payload.name.strip(),
        "db_type": payload.db_type.strip().lower() or "sqlserver",
        "db_host": payload.db_host.strip(),
        "db_port": payload.db_port.strip(),
        "db_name": payload.db_name.strip(),
        "db_user": payload.db_user.strip(),
        "db_password": payload.db_password,
        "created_at": now,
        "updated_at": now,
    }
    store.setdefault("projects", []).append(project)
    if not store.get("active_project_id"):
        store["active_project_id"] = project_id
    _save_projects_store(store)
    return {"status": "ok", "project": _sanitize_project(project)}


@app.put("/api/projects/{project_id}")
async def update_project(project_id: str, payload: ProjectPayload):
    store = _load_projects_store()
    projects = store.get("projects", [])
    for idx, project in enumerate(projects):
        if project.get("id") == project_id:
            projects[idx] = {
                **project,
                "name": payload.name.strip(),
                "db_type": payload.db_type.strip().lower() or "sqlserver",
                "db_host": payload.db_host.strip(),
                "db_port": payload.db_port.strip(),
                "db_name": payload.db_name.strip(),
                "db_user": payload.db_user.strip(),
                "db_password": payload.db_password,
                "updated_at": datetime.now().isoformat(timespec="seconds"),
            }
            _save_projects_store(store)
            return {"status": "ok", "project": _sanitize_project(projects[idx])}
    raise HTTPException(status_code=404, detail="项目不存在")


@app.delete("/api/projects/{project_id}")
async def delete_project(project_id: str):
    store = _load_projects_store()
    projects = store.get("projects", [])
    if store.get("active_project_id") == project_id:
        raise HTTPException(status_code=400, detail="当前项目正在使用，不能删除")
    new_projects = [p for p in projects if p.get("id") != project_id]
    if len(new_projects) == len(projects):
        raise HTTPException(status_code=404, detail="项目不存在")
    store["projects"] = new_projects
    _save_projects_store(store)
    return {"status": "ok"}


@app.post("/api/projects/{project_id}/activate")
async def activate_project(project_id: str):
    store = _load_projects_store()
    if not any(p.get("id") == project_id for p in store.get("projects", [])):
        raise HTTPException(status_code=404, detail="项目不存在")
    store["active_project_id"] = project_id
    _save_projects_store(store)
    return {"status": "ok", "active_project_id": project_id}


@app.post("/api/projects/test-connection")
async def test_project_connection(payload: TestConnectionPayload):
    from scripts.db_helper import test_connection
    ok, detail = test_connection({
        "db_type": payload.db_type,
        "db_host": payload.db_host,
        "db_port": payload.db_port,
        "db_name": payload.db_name,
        "db_user": payload.db_user,
        "db_password": payload.db_password,
    })
    if not ok:
        raise HTTPException(status_code=400, detail=detail)
    return {"status": "ok", "detail": detail}


@app.post("/chat")
async def chat(req: ChatRequest):
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="未配置 ANTHROPIC_API_KEY，请在 .env 文件中添加。"
        )

    client = anthropic.Anthropic(
        api_key=api_key,
        base_url=os.getenv("ANTHROPIC_BASE_URL") or None,
    )
    model = req.model or "claude-sonnet-4-6"

    try:
        return _build_rag_response(req, client, model)
    except anthropic.AuthenticationError:
        raise HTTPException(status_code=401, detail="ANTHROPIC_API_KEY 无效，请检查配置。")
    except anthropic.RateLimitError:
        raise HTTPException(status_code=429, detail="API 请求频率超限，请稍后重试。")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Claude API 调用失败：{str(e)}")


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="未配置 ANTHROPIC_API_KEY，请在 .env 文件中添加。")

    client = anthropic.Anthropic(
        api_key=api_key,
        base_url=os.getenv("ANTHROPIC_BASE_URL") or None,
    )
    model = req.model or "claude-sonnet-4-6"

    def event_generator():
        try:
            result = _build_rag_response(req, client, model)
            reply = result.get("reply", "")
            # 简单文本流：逐字推送
            for ch in reply:
                yield _sse_chunk("delta", {"text": ch})
            yield _sse_chunk("done", {"reply": reply})
        except Exception as e:
            yield _sse_chunk("error", {"message": str(e)})

    return StreamingResponse(event_generator(), media_type="text/event-stream")


class GenerateDocRequest(BaseModel):
    name: str          # 表名或存储过程名
    doc_type: str      # "table" 或 "procedure"
    model: Optional[str] = None


def _determine_save_path(name: str, doc_type: str) -> pathlib.Path:
    """根据名称前缀判断保存目录"""
    n = name.lower()
    if doc_type == "table":
        if n.startswith(("eemployee", "ecd_", "ebg_", "evw_")):
            subdir = "tables/员工模块"
        elif n.startswith(("ocompany", "odepartment", "ojob", "ocd_")):
            subdir = "tables/组织模块"
        elif n.startswith(("abalance", "ashift", "aplan_", "acd_", "aemployee")):
            subdir = "tables/考勤模块"
        elif n.startswith(("skypay", "ccd_")):
            subdir = "tables/薪酬模块"
        else:
            subdir = "tables/其他"
    else:
        if n.startswith(("esp_", "esp_", "efn_")):
            subdir = "procedures/员工管理"
        elif n.startswith(("asp_", "afn_")):
            subdir = "procedures/考勤管理"
        elif n.startswith(("csp_", "cfn_", "skypay")):
            subdir = "procedures/薪酬计算"
        elif n.startswith("osp_"):
            subdir = "procedures/组织管理"
        else:
            subdir = "procedures/其他"
    save_dir = ROOT_DIR / subdir
    save_dir.mkdir(parents=True, exist_ok=True)
    return save_dir / f"{name}.md"


def _update_index(name: str, doc_path: pathlib.Path, doc_type: str, desc: str):
    """将新文档条目追加到 index.md"""
    index_path = ROOT_DIR / "index.md"
    rel_path = doc_path.relative_to(ROOT_DIR).as_posix()
    label = "表结构" if doc_type == "table" else "存储过程"
    line = f"| {name} | {desc} | [{label}]({rel_path}) |\n"
    if index_path.exists():
        content = index_path.read_text(encoding="utf-8")
        if rel_path in content:
            return  # 已存在，不重复追加
        index_path.write_text(content + line, encoding="utf-8")
    else:
        index_path.write_text(
            f"# EHR 知识库索引\n\n| 名称 | 描述 | 文档 |\n|------|------|------|\n{line}",
            encoding="utf-8"
        )


def _git_commit(doc_path: pathlib.Path, name: str):
    """git add + commit"""
    import subprocess
    repo = ROOT_DIR
    index_path = ROOT_DIR / "index.md"
    try:
        subprocess.run(
            ["git", "add", str(doc_path), str(index_path)],
            cwd=str(repo), capture_output=True
        )
        msg = f"docs: 自动生成 {name} 文档 [CLAUDE_AI]"
        subprocess.run(
            ["git", "commit", "-m", msg],
            cwd=str(repo), capture_output=True
        )
    except Exception:
        pass  # git 不可用时静默跳过


# ── /generate-doc 接口：生成并保存文档
@app.post("/generate-doc")
async def generate_doc(req: GenerateDocRequest):
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="未配置 ANTHROPIC_API_KEY")

    name = req.name.strip()
    doc_type = req.doc_type  # "table" or "procedure"

    # 1. 查数据库获取原始数据
    db_context = _query_db_context([name])
    if not db_context:
        raise HTTPException(status_code=404, detail=f"数据库中未找到 {name}，请确认名称正确")

    # 2. 检查本地是否已有文档
    save_path = _determine_save_path(name, doc_type)
    existing = ""
    if save_path.exists():
        existing = f"\n\n已有本地文档内容：\n{save_path.read_text(encoding='utf-8')[:1000]}"

    # 3. 构建生成文档的 Prompt
    if doc_type == "procedure":
        task_prompt = f"""请根据以下存储过程代码，按照8大模块结构生成完整的知识库文档：

{db_context}{existing}

文档要求：
- 面向HR同学，语言通俗，禁止大量代码
- 按照：功能概述 / 计算方案 / 使用前提 / 核算内容详解 / 核算流程（ASCII流程图） / 结果字段说明 / 常见问题（Q&A） / 版本更新记录 八个模块组织
- 公式用文字+符号表示，必须配举例说明
- 最后加"📌 技术参考"章节附上关键SQL逻辑
- 开头加frontmatter：title、module、updated（{__import__('datetime').date.today()}）"""
    else:
        task_prompt = f"""请根据以下表结构，生成完整的知识库文档：

{db_context}{existing}

文档要求：
- 面向HR同学，语言通俗
- 包含：表用途说明 / 字段详解（每个字段的业务含义+取值规则） / 常见查询场景 / 注意事项
- 字段说明不要只列类型，要说明业务用途
- 开头加frontmatter：title、module、updated（{__import__('datetime').date.today()}）"""

    # 4. 调用 Claude 生成文档
    client = anthropic.Anthropic(
        api_key=api_key,
        base_url=os.getenv("ANTHROPIC_BASE_URL") or None,
    )
    try:
        response = client.messages.create(
            model=req.model or "claude-sonnet-4-6",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": task_prompt}],
        )
        doc_content = response.content[0].text if response.content else ""
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Claude API 调用失败：{e}")

    if not doc_content:
        raise HTTPException(status_code=500, detail="Claude 返回内容为空")

    # 5. 保存文档
    save_path.write_text(doc_content, encoding="utf-8")

    # 6. 更新 index.md
    first_line = doc_content.split("\n")[0].lstrip("#").strip()
    desc = first_line[:40] if first_line else name
    _update_index(name, save_path, doc_type, desc)

    # 7. git commit
    _git_commit(save_path, name)

    rel = save_path.relative_to(ROOT_DIR).as_posix()
    return {
        "status": "ok",
        "path": rel,
        "message": f"文档已保存到 {rel}，index.md 已更新",
    }
@app.post("/search")
async def search(req: SearchRequest):
    items = load_knowledge_index()
    q = req.query.lower()
    results = []
    for item in items:
        score = 0
        if q in item["name"].lower():
            score += 3
        if q in item["desc"].lower():
            score += 2
        if q in item["path"].lower():
            score += 1
        if q in item["category"].lower() or q in item["group"].lower():
            score += 1
        if score > 0:
            results.append({**item, "_score": score})
    results.sort(key=lambda x: x["_score"], reverse=True)
    for r in results:
        r.pop("_score", None)
    return {"results": results[:10]}


# ── /api/index 接口
@app.get("/api/index")
async def get_index():
    return {"items": load_knowledge_index()}


@app.get("/api/knowledge-miss-log")
async def get_knowledge_miss_log(limit: int = 50):
    """返回最近的知识库未命中日志（最新在前）"""
    if not MISS_LOG_FILE.exists():
        return {"items": [], "total": 0}
    lines = MISS_LOG_FILE.read_text(encoding="utf-8").strip().splitlines()
    entries = []
    for line in reversed(lines):
        try:
            entries.append(json.loads(line))
        except Exception:
            pass
        if len(entries) >= limit:
            break
    return {"items": entries, "total": len(lines)}


def _extract_proc_candidates(text: str) -> list[str]:
    """从 search_db_objects / 预取结果文本里提取候选存储过程名"""
    if not text:
        return []
    candidates = []
    seen = set()
    for match in re.findall(r"\b([aeoc][A-Z][A-Za-z0-9_]+|skyPay[A-Za-z0-9_]+|[acoe]SP_[A-Za-z0-9_]+|[acoe]FN_[A-Za-z0-9_]+)\b", text):
        key = match.lower()
        if key not in seen:
            seen.add(key)
            candidates.append(match)
    return candidates[:5]


def _question_wants_proc_code_and_explanation(text: str) -> bool:
    if not text:
        return False
    return ("存储过程" in text) and (
        any(k in text for k in ["代码", "查出来", "查出", "解读", "解释", "逻辑", "看看"])
    )


def _build_prefetch_context_block(user_query: str, prefetch_result: str) -> str:
    """把预取数据库线索包装成合法文本上下文，供 Claude 参考"""
    return (
        "【系统预取线索】\n"
        f"用户问题：{user_query}\n\n"
        "知识库可能未命中，系统已预先从数据库中查询到以下业务线索。"
        "这些内容仅作为参考上下文，不代表最终结论；你仍需自行决定是否继续调用工具深入查询。\n\n"
        f"{prefetch_result}"
    )


# ══════════════════════════════════════════
# Agent 模式
# ══════════════════════════════════════════

AGENT_SESSIONS: dict = {}  # session_id → {messages, events, pending_approval, db_config}

AGENT_SYSTEM_PROMPT = """你是 EHR 数据库知识库 AI Agent，专门协助 实施 同学理解系统数据、解读存储过程、修改存储过程、生成文档。

## 行为准则
1. **先思考再行动**：收到问题后先判断是否已有足够信息，不足时主动调用工具查询。
2. **工具优先**：能查到的信息必须查，不要靠猜测和记忆。
3. **通俗解释**：最终回答面向 实施 同学，语言通俗，专业术语需解释，禁止大量堆砌代码。
4. **受控写入**：所有写入操作（保存文档、更新索引、git提交）必须先请求用户批准，不可静默执行。

## 工具使用策略
- 问数量/规则/字段含义 → 先 `search_knowledge` 找文档，再 `read_knowledge_doc` 读取，最后回答
- **如果 `search_knowledge` 没找到结果，不要停下，继续改用数据库工具查找**：
  - 已知表名/存储过程名 → 用 `get_procedure_code` / `get_table_schema` / `get_field_translations`
  - 只有业务关键词（如“加班确认”“入职”“转正”）→ 用 `search_db_objects` 查窗口、按钮、存储过程线索
- **如果用户明确要求“把某个业务对应的存储过程代码查出来，并解读这个存储过程”**：
  - 当你已经从窗口/按钮线索中拿到候选存储过程名后，必须继续调用 `get_procedure_code` 读取候选过程代码
  - 不要停在 `search_db_objects` 的结果上直接结束
  - 最终回答要同时包含：存储过程名、代码线索、业务解读
- 问存储过程 → `get_procedure_code` 获取代码后解读
- 问未知表 → `get_table_schema` + `get_field_translations` 联合理解
- 问当前数据库 → `get_active_project` 确认项目
- 要生成文档 → 先查库，再生成，再请求 save_generated_doc 审批
- 如果知识库和数据库都查不到，再明确告诉用户没找到，并提示补充更准确的对象名或页面名称

## 模块前缀（快速判断归属）
- 存储过程：eSP_/esp_/eFN_ → 员工 | aSP_/asp_/aFN_ → 考勤 | cSP_/cFN_/skyPay → 薪酬 | oSP_ → 组织
- 表：eemployee/ecd_/ebg_ → 员工 | ocompany/odepartment/ojob → 组织 | abalance/ashift/aplan_/acd_ → 考勤 | skypay/ccd_ → 薪酬
"""

# 工具定义
AGENT_TOOLS = [
    {
        "name": "search_knowledge",
        "description": "在知识库索引中搜索相关文档，返回命中的文档列表（名称、描述、路径）。优先用于快速定位知识库中是否有相关内容。",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "搜索关键词，例如表名、存储过程名、模块名"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "read_knowledge_doc",
        "description": "读取一篇知识库文档的完整内容（Markdown 格式）。参数 path 来自 search_knowledge 的返回结果。",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "文档相对路径，例如 tables/员工模块/eemployee.md"}
            },
            "required": ["path"]
        }
    },
    {
        "name": "get_active_project",
        "description": "获取当前启用的数据库项目信息（项目名称、数据库类型、主机、库名）。在执行数据库查询前可先调用确认连接目标。",
        "input_schema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "search_db_objects",
        "description": "当知识库没有命中时，按业务关键词在数据库中查找相关窗口、按钮、存储过程调用线索。例如传入‘加班确认’、‘入职’、‘转正’。",
        "input_schema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "description": "业务关键词，例如 加班确认、入职、转正"}
            },
            "required": ["keyword"]
        }
    },
    {
        "name": "get_procedure_code",
        "description": "从当前项目数据库中查询指定存储过程的完整代码。适合解读存储过程时使用。",
        "input_schema": {
            "type": "object",
            "properties": {
                "proc_name": {"type": "string", "description": "存储过程名，例如 aSP_CalcAttend"}
            },
            "required": ["proc_name"]
        }
    },
    {
        "name": "get_table_schema",
        "description": "从当前项目数据库中查询指定表的字段结构（字段名、类型、是否可空）。",
        "input_schema": {
            "type": "object",
            "properties": {
                "table_name": {"type": "string", "description": "表名，例如 eemployee"}
            },
            "required": ["table_name"]
        }
    },
    {
        "name": "get_field_translations",
        "description": "从当前项目数据库中查询指定表字段的业务中文翻译（字段名 → 业务含义）。",
        "input_schema": {
            "type": "object",
            "properties": {
                "table_name": {"type": "string", "description": "表名，例如 eemployee"}
            },
            "required": ["table_name"]
        }
    },
    {
        "name": "save_generated_doc",
        "description": "【需要用户审批】将生成好的文档内容保存到知识库对应目录，并更新 index.md 索引。请求此工具时必须提供完整文档内容。",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "对象名，例如 aemployee 或 aSP_CalcAttend"},
                "doc_type": {"type": "string", "enum": ["table", "procedure"], "description": "文档类型：table（表结构文档）或 procedure（存储过程文档）"},
                "content": {"type": "string", "description": "生成的完整 Markdown 文档内容（含 frontmatter）"},
                "commit": {"type": "boolean", "description": "是否同时执行 git commit（默认 false）", "default": False}
            },
            "required": ["name", "doc_type", "content"]
        }
    }
]

# 需要审批的工具
APPROVAL_REQUIRED_TOOLS = {"save_generated_doc"}


def _execute_agent_tool(name: str, tool_input: dict, db_config: Optional[dict]) -> str:
    """执行只读工具，返回字符串结果"""
    try:
        if name == "search_knowledge":
            query = tool_input.get("query", "").lower()
            items = load_knowledge_index()
            results = []
            for item in items:
                score = 0
                if query in item["name"].lower(): score += 3
                if query in item["desc"].lower(): score += 2
                if query in item["path"].lower(): score += 2
                if query in item.get("category", "").lower(): score += 1
                if score > 0:
                    results.append({**item, "_score": score})
            results.sort(key=lambda x: x["_score"], reverse=True)
            results = results[:8]
            if not results:
                miss_msg = f"未找到与 '{tool_input.get('query')}' 相关的文档。"
                _log_knowledge_miss(
                    query=tool_input.get("query", ""),
                    fallback_result="",
                    session_id="",
                )
                return miss_msg
            lines = [f"找到 {len(results)} 篇相关文档：\n"]
            for r in results:
                lines.append(f"- **{r['name']}**（{r['category']} / {r['group']}）\n  描述：{r['desc']}\n  路径：`{r['path']}`")
            return "\n".join(lines)

        elif name == "read_knowledge_doc":
            path = tool_input.get("path", "")
            try:
                doc_path = ROOT_DIR / path
                if not doc_path.exists():
                    return f"文档不存在：{path}"
                content = doc_path.read_text(encoding="utf-8")
                # Agent 模式允许读更多内容
                return content[:6000] + ("\n\n[内容已截断，文档共 {} 字符]".format(len(content)) if len(content) > 6000 else "")
            except Exception as e:
                return f"读取文档失败：{e}"

        elif name == "get_active_project":
            project = _get_active_project()
            if not project:
                return "当前未配置启用项目，将使用环境变量中的数据库连接。"
            return (
                f"当前启用项目：**{project['name']}**\n"
                f"- 数据库类型：{project.get('db_type', 'sqlserver')}\n"
                f"- 主机：{project.get('db_host')}\n"
                f"- 库名：{project.get('db_name')}"
            )

        elif name == "search_db_objects":
            keyword = tool_input.get("keyword", "").strip()
            if not keyword:
                return "关键词为空，无法查找数据库对象。"
            try:
                from scripts.db_helper import get_conn, get_db_config
            except ImportError:
                return "数据库驱动未安装，无法执行数据库对象检索。"

            cfg = get_db_config(db_config)
            db_type = cfg['db_type']
            if db_type != 'sqlserver':
                return f"当前数据库类型是 {db_type}，暂未实现 search_db_objects，仅支持 SQL Server。"

            conn = get_conn(cfg)
            cursor = conn.cursor()
            like_value = f"%{keyword}%"
            lines = []

            # 1. 先查窗口
            try:
                cursor.execute("""
                    SELECT TOP 10 ID, Title, Remark
                    FROM skyWindow
                    WHERE Title LIKE ?
                    ORDER BY ID
                """, like_value)
                rows = cursor.fetchall()
                if rows:
                    lines.append("### 相关窗口")
                    for r in rows:
                        lines.append(f"- 窗口ID={r[0]}，名称={r[1]}，备注={r[2] or ''}")
            except Exception:
                pass

            # 2. 再查按钮与绑定存储过程
            found_proc_names = []
            rows = []
            try:
                cursor.execute("""
                    SELECT TOP 20
                        w.ID        AS 窗口ID,
                        w.Title     AS 窗口名称,
                        t.ID        AS 按钮ID,
                        t.Title     AS 按钮名称,
                        t.SQLWhenClick AS 存储过程调用,
                        t.xOrder    AS 排序
                    FROM skyWindow w
                    LEFT JOIN skyWinTools t ON t.WIND = w.ID
                    WHERE (w.Title LIKE ? OR t.Title LIKE ? OR t.SQLWhenClick LIKE ?)
                      AND t.SQLWhenClick IS NOT NULL
                    ORDER BY w.ID, t.xOrder
                """, like_value, like_value, like_value)
                rows = cursor.fetchall()
                if rows:
                    lines.append("\n### 相关按钮/存储过程")
                    for r in rows:
                        sql_call = str(r[4] or "")
                        proc_match = re.match(r"([A-Za-z_][A-Za-z0-9_]*)", sql_call.strip())
                        proc_name = proc_match.group(1) if proc_match else ""
                        if proc_name and proc_name not in found_proc_names:
                            found_proc_names.append(proc_name)
                        lines.append(f"- 窗口={r[1]}（ID={r[0]}），按钮={r[3]}（ID={r[2]}），排序={r[5]}，调用={sql_call}")
            except Exception:
                pass

            # 3. 如果找到按钮，再补查参数
            if rows:
                try:
                    button_ids = [r[2] for r in rows if r[2] is not None][:5]
                    if button_ids:
                        placeholders = ",".join(["?"] * len(button_ids))
                        cursor.execute(f"""
                            SELECT TOP 50 TBID, Title, PMKey, xNotNull, xValue
                            FROM skyWinToolParameters
                            WHERE TBID IN ({placeholders})
                            ORDER BY TBID, xOrder
                        """, *button_ids)
                        param_rows = cursor.fetchall()
                        if param_rows:
                            lines.append("\n### 按钮参数")
                            for pr in param_rows:
                                lines.append(f"- 按钮ID={pr[0]}，参数={pr[1]}，键名={pr[2]}，必填={pr[3]}，默认值={pr[4] or ''}")
                except Exception:
                    pass
            conn.close()

            if not lines:
                return f"数据库中未找到与‘{keyword}’相关的窗口、按钮或存储过程线索。"

            if found_proc_names:
                lines.append("\n### 提取出的候选存储过程")
                for p in found_proc_names[:10]:
                    lines.append(f"- {p}")
                lines.append("\n> 建议下一步继续调用 `get_procedure_code` 读取候选存储过程代码。")

            return "\n".join(lines)

        elif name == "get_procedure_code":
            try:
                from scripts.db_helper import get_procedure_code as _get_proc
            except ImportError:
                return "数据库驱动未安装，无法查询存储过程。"
            proc_name = tool_input.get("proc_name", "")
            code = _get_proc(proc_name, db_config=db_config)
            if not code or len(code) < 10:
                return f"数据库中未找到存储过程：{proc_name}。请确认名称是否正确。"
            preview = code[:4000]
            return f"存储过程 `{proc_name}` 代码（共 {len(code)} 字符）：\n```sql\n{preview}\n```" + ("\n[已截断]" if len(code) > 4000 else "")

        elif name == "get_table_schema":
            try:
                from scripts.db_helper import get_table_columns as _get_cols
            except ImportError:
                return "数据库驱动未安装，无法查询表结构。"
            table_name = tool_input.get("table_name", "")
            cols = _get_cols(table_name, db_config=db_config)
            if not cols:
                return f"数据库中未找到表：{table_name}。请确认名称是否正确。"
            lines = ["| 字段名 | 类型 | 可空 |", "|--------|------|------|"]
            for col in cols[:40]:
                lines.append(f"| {col[0]} | {col[1]} | {col[5] if len(col) > 5 else ''} |")
            return f"表 `{table_name}` 共 {len(cols)} 个字段：\n\n" + "\n".join(lines)

        elif name == "get_field_translations":
            try:
                from scripts.db_helper import get_field_translations as _get_trans
            except ImportError:
                return "数据库驱动未安装，无法查询字段翻译。"
            table_name = tool_input.get("table_name", "")
            trans = _get_trans(table_name, db_config=db_config)
            if not trans:
                return f"未找到 `{table_name}` 的字段业务翻译（该表可能不在 skywinformdatacols 中）。"
            lines = ["| 字段名 | 业务含义 |", "|--------|---------|"]
            for k, v in list(trans.items())[:40]:
                lines.append(f"| {k} | {v} |")
            return f"表 `{table_name}` 共 {len(trans)} 个字段翻译：\n\n" + "\n".join(lines)

    except Exception as e:
        return f"工具 {name} 执行失败：{e}"

    return f"未知工具：{name}"


def _looks_like_knowledge_miss(tool_name: str, result_text: str) -> bool:
    return tool_name == "search_knowledge" and ("未找到" in result_text or "相关的文档" in result_text)


def _extract_keyword_from_messages(messages: list) -> str:
    """从最近一条用户消息中提取回退用关键词"""
    for msg in reversed(messages):
        if msg.get("role") == "user":
            text = msg.get("content", "")
            if isinstance(text, str) and text.strip():
                # 去掉常见语气词，保留业务关键词
                cleaned = re.sub(r"[，。！？、,.!?]", " ", text)
                cleaned = re.sub(r"\b(帮我|请|一下|找一下|查一下|查找|找到|相关|存储过程|表|文档|知识库)\b", " ", cleaned)
                cleaned = re.sub(r"\s+", " ", cleaned).strip()
                return cleaned or text.strip()
    return ""


def _append_auto_fallback_tool(tool_results: list, events: list, session: dict, db_config: Optional[dict], session_id: str = "") -> None:
    """知识库未命中时，自动补查数据库线索，并记录日志"""
    keyword = _extract_keyword_from_messages(session.get("messages", []))
    if not keyword:
        return

    auto_input = {"keyword": keyword}
    auto_result = _execute_agent_tool("search_db_objects", auto_input, db_config)

    # 记录知识库未命中日志
    _log_knowledge_miss(
        query=keyword,
        fallback_result=auto_result,
        session_id=session_id,
    )
    events.append({
        "type": "tool_use",
        "name": "search_db_objects",
        "input": auto_input,
        "auto_fallback": True,
    })
    events.append({
        "type": "tool_result",
        "name": "search_db_objects",
        "result": auto_result[:300] + ("..." if len(auto_result) > 300 else ""),
        "auto_fallback": True,
    })

    # 注意：这里不能往 tool_results 里追加伪造的 tool_use_id。
    # 自动回退结果只用于前端日志展示，不直接作为 Claude API 的 tool_result 回传。

def _execute_approved_tool(name: str, payload: dict, db_config: Optional[dict]) -> str:
    """执行审批后的受控写入工具"""
    if name == "save_generated_doc":
        obj_name = payload.get("name", "")
        doc_type = payload.get("doc_type", "table")
        content = payload.get("content", "")
        do_commit = payload.get("commit", False)

        if not content:
            return "文档内容为空，无法保存。"

        save_path = _determine_save_path(obj_name, doc_type)
        save_path.write_text(content, encoding="utf-8")

        first_line = content.split("\n")[0].lstrip("#-").strip()[:40] or obj_name
        _update_index(obj_name, save_path, doc_type, first_line)

        msg = f"文档已保存：{save_path.relative_to(ROOT_DIR).as_posix()}"

        if do_commit:
            _git_commit(save_path, obj_name)
            msg += "，已执行 git commit"

        return msg

    return f"未知写入工具：{name}"


class AgentChatRequest(BaseModel):
    messages: list[Message]
    model: Optional[str] = None
    session_id: Optional[str] = None


class AgentApproveRequest(BaseModel):
    session_id: str
    action_id: str
    approved: bool = True


@app.post("/agent/chat")
async def agent_chat(req: AgentChatRequest):
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="未配置 ANTHROPIC_API_KEY")

    client = anthropic.Anthropic(
        api_key=api_key,
        base_url=os.getenv("ANTHROPIC_BASE_URL") or None,
    )
    model = req.model or "claude-opus-4-6"
    db_config = _get_active_db_config()

    # 初始化或恢复会话
    session_id = req.session_id or f"agent_{datetime.now().strftime('%Y%m%d%H%M%S')}_{id(req)}"
    session = AGENT_SESSIONS.setdefault(session_id, {
        "messages": [],
        "events": [],
        "db_config": db_config,
    })

    latest_user_text = ""
    for m in reversed(req.messages):
        if m.role == "user" and m.content.strip():
            latest_user_text = m.content.strip()
            break

    # 把前端的新消息追加到会话历史
    for m in req.messages:
        if m.role in ("user", "assistant") and m.content.strip():
            # 避免重复追加
            if not session["messages"] or session["messages"][-1].get("content") != m.content:
                session["messages"].append({"role": m.role, "content": m.content})

    events = []

    # 预处理回退：如果用户问题不是明显对象名，先主动补查数据库线索，让 Agent 更容易继续
    try:
        extracted_names = _extract_table_or_proc(latest_user_text) if latest_user_text else []
        if latest_user_text and not extracted_names:
            auto_input = {"keyword": latest_user_text}
            auto_result = _execute_agent_tool("search_db_objects", auto_input, db_config)
            events.append({
                "type": "tool_use",
                "name": "search_db_objects",
                "input": auto_input,
                "auto_prefetch": True,
            })
            events.append({
                "type": "tool_result",
                "name": "search_db_objects",
                "result": auto_result[:300] + ("..." if len(auto_result) > 300 else ""),
                "auto_prefetch": True,
            })
            # 合法注入 Claude 上下文：作为普通 assistant 文本消息加入历史，
            # 明确标识为“系统预取线索”，供后续推理参考。
            session["messages"].append({
                "role": "assistant",
                "content": _build_prefetch_context_block(latest_user_text, auto_result),
            })

            # 如果用户明确要“查代码并解读存储过程”，并且已经能从线索里提取候选过程，
            # 则把候选过程代码也预取进上下文，推动模型继续解读，而不是停在线索层。
            if _question_wants_proc_code_and_explanation(latest_user_text):
                proc_candidates = _extract_proc_candidates(auto_result)
                prefetched_codes = []
                for proc_name in proc_candidates[:3]:
                    proc_code_text = _execute_agent_tool("get_procedure_code", {"proc_name": proc_name}, db_config)
                    events.append({
                        "type": "tool_use",
                        "name": "get_procedure_code",
                        "input": {"proc_name": proc_name},
                        "auto_prefetch": True,
                    })
                    events.append({
                        "type": "tool_result",
                        "name": "get_procedure_code",
                        "result": proc_code_text[:300] + ("..." if len(proc_code_text) > 300 else ""),
                        "auto_prefetch": True,
                    })
                    prefetched_codes.append(f"候选存储过程 `{proc_name}` 代码预取结果：\n{proc_code_text}")

                if prefetched_codes:
                    session["messages"].append({
                        "role": "assistant",
                        "content": "【系统补充代码预取】\n\n" + "\n\n".join(prefetched_codes),
                    })
    except Exception:
        pass

    MAX_TURNS = 10

    for turn in range(MAX_TURNS):
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            system=AGENT_SYSTEM_PROMPT,
            messages=session["messages"],
            tools=AGENT_TOOLS,
        )

        # 把 assistant 消息追加到历史
        session["messages"].append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            # 提取最终文字回答
            reply = ""
            for block in response.content:
                if hasattr(block, "type") and block.type == "text":
                    reply = block.text
                    break
            if not reply.strip():
                reply = _fallback_agent_reply(events)
            AGENT_SESSIONS[session_id]["events"].extend(events)
            return {
                "status": "completed",
                "reply": reply,
                "session_id": session_id,
                "events": events,
            }

        if response.stop_reason == "tool_use":
            tool_use_blocks = [b for b in response.content if hasattr(b, "type") and b.type == "tool_use"]
            tool_results = []

            for tool_block in tool_use_blocks:
                tool_name = tool_block.name
                tool_input = dict(tool_block.input)
                events.append({
                    "type": "tool_use",
                    "name": tool_name,
                    "input": tool_input,
                })

                if tool_name in APPROVAL_REQUIRED_TOOLS:
                    # 需要审批，先暂停
                    action_id = f"act_{session_id}_{tool_block.id}"
                    AGENT_SESSIONS[session_id]["pending_approval"] = {
                        "action_id": action_id,
                        "tool_use_id": tool_block.id,
                        "tool": tool_name,
                        "payload": tool_input,
                        "messages_snapshot": list(session["messages"]),
                    }
                    AGENT_SESSIONS[session_id]["events"].extend(events)
                    events.append({
                        "type": "approval_required",
                        "action_id": action_id,
                        "tool": tool_name,
                        "summary": _build_approval_summary(tool_name, tool_input),
                    })
                    return {
                        "status": "needs_approval",
                        "reply": "",
                        "session_id": session_id,
                        "events": events,
                        "approval": {
                            "action_id": action_id,
                            "tool": tool_name,
                            "summary": _build_approval_summary(tool_name, tool_input),
                            "payload_preview": {k: (v[:200] + "..." if isinstance(v, str) and len(v) > 200 else v)
                                                for k, v in tool_input.items()},
                        }
                    }

                # 只读工具直接执行
                result_text = _execute_agent_tool(tool_name, tool_input, db_config)
                events.append({
                    "type": "tool_result",
                    "name": tool_name,
                    "result": result_text[:300] + ("..." if len(result_text) > 300 else ""),
                })
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_block.id,
                    "content": result_text,
                })

                # 如果知识库没命中，自动补查数据库线索
                if _looks_like_knowledge_miss(tool_name, result_text):
                    _append_auto_fallback_tool(tool_results, events, session, db_config, session_id=session_id)

            session["messages"].append({"role": "user", "content": tool_results})

    # 超出最大轮次
    AGENT_SESSIONS[session_id]["events"].extend(events)
    return {
        "status": "completed",
        "reply": "已达到最大执行轮次，请尝试简化问题或分步提问。",
        "session_id": session_id,
        "events": events,
    }


def _build_approval_summary(tool_name: str, payload: dict) -> str:
    if tool_name == "save_generated_doc":
        name = payload.get("name", "")
        doc_type = payload.get("doc_type", "")
        do_commit = payload.get("commit", False)
        path = _determine_save_path(name, doc_type).relative_to(ROOT_DIR).as_posix()
        action_desc = f"保存文档到 `{path}`，更新 index.md"
        if do_commit:
            action_desc += "，执行 git commit"
        return action_desc
    return f"执行 {tool_name}"


def _fallback_agent_reply(events: list) -> str:
    """当模型没有文本回复时，基于工具执行结果给用户一个可读摘要"""
    if not events:
        return "Agent 已完成，但没有返回文字说明。"

    tool_results = [e for e in events if e.get("type") == "tool_result"]
    if tool_results:
        latest = tool_results[-1]
        result = latest.get("result", "")
        name = latest.get("name", "")
        return f"我已经完成查询。\n\n### 最近一步\n- 工具：`{name}`\n- 结果：{result or '无结果'}\n\n如果你希望，我可以继续根据这一步结果做更具体的解释。"

    approval_events = [e for e in events if e.get("type") == "approval_required"]
    if approval_events:
        return f"我已经整理好下一步操作：{approval_events[-1].get('summary', '等待审批')}。请确认后我再继续。"

    return "Agent 已完成当前任务，但没有生成可展示的文本说明。"


@app.post("/agent/approve")
async def agent_approve(req: AgentApproveRequest):
    session = AGENT_SESSIONS.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Agent 会话不存在或已过期")

    pending = session.get("pending_approval")
    if not pending or pending.get("action_id") != req.action_id:
        raise HTTPException(status_code=400, detail="找不到对应的待审批动作")

    tool_name = pending["tool"]
    payload = pending["payload"]
    tool_use_id = pending["tool_use_id"]
    db_config = session.get("db_config")

    if not req.approved:
        # 用户拒绝：告知模型操作被取消
        session["messages"].append({
            "role": "user",
            "content": [{
                "type": "tool_result",
                "tool_use_id": tool_use_id,
                "content": "用户已取消该操作，请终止相关任务并告知用户。",
                "is_error": True,
            }]
        })
        session.pop("pending_approval", None)
        return {
            "status": "cancelled",
            "reply": "操作已取消。",
            "session_id": req.session_id,
            "events": [{"type": "approval_cancelled", "tool": tool_name}],
        }

    # 执行写入工具
    result_text = _execute_approved_tool(tool_name, payload, db_config)

    # 把结果反馈给 Claude，继续 tool loop
    session["messages"].append({
        "role": "user",
        "content": [{
            "type": "tool_result",
            "tool_use_id": tool_use_id,
            "content": result_text,
        }]
    })
    session.pop("pending_approval", None)

    # 继续 Agent loop
    api_key = os.getenv("ANTHROPIC_API_KEY")
    client = anthropic.Anthropic(
        api_key=api_key,
        base_url=os.getenv("ANTHROPIC_BASE_URL") or None,
    )
    events = [{"type": "approval_executed", "tool": tool_name, "result": result_text}]

    MAX_TURNS = 5
    for _ in range(MAX_TURNS):
        model = "claude-opus-4-6"
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            system=AGENT_SYSTEM_PROMPT,
            messages=session["messages"],
            tools=AGENT_TOOLS,
        )
        session["messages"].append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            reply = ""
            for block in response.content:
                if hasattr(block, "type") and block.type == "text":
                    reply = block.text
                    break
            if not reply.strip():
                reply = _fallback_agent_reply(events)
            session["events"].extend(events)
            return {
                "status": "completed",
                "reply": reply,
                "session_id": req.session_id,
                "events": events,
            }

        if response.stop_reason == "tool_use":
            tool_use_blocks = [b for b in response.content if hasattr(b, "type") and b.type == "tool_use"]
            tool_results = []
            for tool_block in tool_use_blocks:
                t_name = tool_block.name
                t_input = dict(tool_block.input)
                events.append({"type": "tool_use", "name": t_name, "input": t_input})
                if t_name in APPROVAL_REQUIRED_TOOLS:
                    action_id = f"act_{req.session_id}_{tool_block.id}"
                    session["pending_approval"] = {
                        "action_id": action_id,
                        "tool_use_id": tool_block.id,
                        "tool": t_name,
                        "payload": t_input,
                    }
                    events.append({"type": "approval_required", "action_id": action_id, "tool": t_name,
                                   "summary": _build_approval_summary(t_name, t_input)})
                    session["events"].extend(events)
                    return {
                        "status": "needs_approval",
                        "reply": "",
                        "session_id": req.session_id,
                        "events": events,
                        "approval": {
                            "action_id": action_id,
                            "tool": t_name,
                            "summary": _build_approval_summary(t_name, t_input),
                            "payload_preview": {k: (v[:200] + "..." if isinstance(v, str) and len(v) > 200 else v)
                                                for k, v in t_input.items()},
                        }
                    }
                result_t = _execute_agent_tool(t_name, t_input, db_config)
                events.append({"type": "tool_result", "name": t_name, "result": result_t[:300]})
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_block.id,
                    "content": result_t,
                })
                if _looks_like_knowledge_miss(t_name, result_t):
                    _append_auto_fallback_tool(tool_results, events, session, db_config, session_id=req.session_id or "")
            session["messages"].append({"role": "user", "content": tool_results})

    session["events"].extend(events)
    return {
        "status": "completed",
        "reply": "任务已完成。",
        "session_id": req.session_id,
        "events": events,
    }



# ── 静态文件：挂载到 /static 路径
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

# ── 知识库文档目录静态挂载（tables/ procedures/ rules/ docs/）
for _subdir in ("tables", "procedures", "rules", "docs"):
    _path = ROOT_DIR / _subdir
    if _path.exists():
        app.mount(f"/{_subdir}", StaticFiles(directory=str(_path)), name=_subdir)


@app.get("/doc-viewer")
async def doc_viewer():
    return FileResponse(str(WEB_DIR / "doc-viewer.html"))


# ── 首页：直接返回 index.html
@app.get("/")
async def index():
    return FileResponse(str(WEB_DIR / "index.html"))


# ── 启动入口
if __name__ == "__main__":
    import uvicorn
    print("EHR Knowledge Copilot 启动中...")
    print("访问地址：http://localhost:8000")
    print("接口文档：http://localhost:8000/docs")
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True, app_dir=str(WEB_DIR))
