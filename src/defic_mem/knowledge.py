"""alib 知识管理核心模块"""

import os
import re
import json
import shutil
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Tuple

# alib 根目录
ALIB_ROOT = Path.home() / ".claude" / "alib"

# 目录结构
DIRS = {
    "solutions": ALIB_ROOT / "global" / "solutions",
    "patterns": ALIB_ROOT / "global" / "patterns",
    "retros": ALIB_ROOT / "global" / "retros",
    "tmp": ALIB_ROOT / "tmp",
}

def get_project_root() -> Optional[Path]:
    """获取当前项目的 alib 知识库根目录"""
    cwd = Path.cwd()
    for parent in [cwd] + list(cwd.parents):
        alib_dir = parent / ".claude" / "alib"
        if alib_dir.exists():
            return alib_dir
    return None

def get_project_knowledge_dirs(project_root: Path = None) -> dict:
    """获取项目知识库目录（兼容新旧两种结构）

    新版: .claude/alib/solutions/ （直接用类型名）
    旧版: .claude/alib/knowledge/solutions/ （有 knowledge/ 包裹）
    """
    proj = project_root or get_project_root()
    if not proj:
        return {}

    types = ["solutions", "patterns", "retros"]

    # 新版: 直接 project_root/solutions/
    dirs = {}
    for t in types:
        d = proj / t
        if d.exists():
            dirs[t] = d

    # 如果新版一个都没找到，尝试旧版: project_root/knowledge/solutions/
    if not dirs:
        for t in types:
            d = proj / "knowledge" / t
            if d.exists():
                dirs[t] = d

    # 如果旧版也没有，创建新版结构
    if not dirs:
        for t in types:
            dirs[t] = proj / t

    return dirs

def discover_all_projects() -> List[dict]:
    """发现所有项目知识库（扫描 projects.json + 自动扫描已知项目）

    Returns:
        [{"name": "项目名", "path": Path, "dirs": {...}}, ...]
    """
    projects = []

    # 1. 从 projects.json 读取注册的项目
    projects_file = ALIB_ROOT / "projects.json"
    registered = []
    if projects_file.exists():
        try:
            data = json.loads(projects_file.read_text(encoding='utf-8'))
            registered = data.get("projects", [])
        except:
            pass

    seen_paths = set()

    for p in registered:
        p_path = Path(p["path"])
        alib_dir = p_path / ".claude" / "alib" if (p_path / ".claude" / "alib").exists() else p_path
        if str(alib_dir) in seen_paths:
            continue
        seen_paths.add(str(alib_dir))
        dirs = get_project_knowledge_dirs(alib_dir)
        if any(d.exists() for d in dirs.values()):
            projects.append({
                "name": p.get("name", alib_dir.parent.name),
                "path": alib_dir,
                "dirs": dirs,
            })

    # 2. 自动扫描常见位置
    scan_patterns = [
        Path.home() / "projects",
        Path.home() / "wwwroot",
    ]
    for base in scan_patterns:
        if base.exists():
            for subdir in base.iterdir():
                if subdir.is_dir():
                    alib_dir = subdir / ".claude" / "alib"
                    if alib_dir.exists() and str(alib_dir) not in seen_paths:
                        seen_paths.add(str(alib_dir))
                        dirs = get_project_knowledge_dirs(alib_dir)
                        if any(d.exists() for d in dirs.values()):
                            projects.append({
                                "name": subdir.name,
                                "path": alib_dir,
                                "dirs": dirs,
                            })

    return projects

def get_all_project_knowledge_dirs() -> dict:
    """获取所有项目的知识库目录（合并后）
    用于跨项目搜索时的统一遍历
    """
    all_dirs = []
    projects = discover_all_projects()
    for proj in projects:
        for ktype, d in proj["dirs"].items():
            all_dirs.append((d, f"project:{proj['name']}", ktype))
    return all_dirs

def ensure_dirs():
    """确保所有目录存在"""
    for d in DIRS.values():
        d.mkdir(parents=True, exist_ok=True)
    proj_dirs = get_project_knowledge_dirs()
    for d in proj_dirs.values():
        d.mkdir(parents=True, exist_ok=True)

def _extract_tags(content: str, title: str = "") -> list:
    """智能提取标签"""
    text = title + " " + content
    tech_keywords = [
        "python", "java", "javascript", "typescript", "vue", "react",
        "docker", "mysql", "redis", "nginx", "spring", "git",
        "linux", "windows", "api", "rest", "sql", "nosql",
        "css", "html", "node", "npm", "pip", "maven", "gradle",
        "kubernetes", "k8s", "ci/cd", "devops", "aws", "azure",
        "imap", "smtp", "email", "excel", "csv", "pdf",
        "tianyancha", "qq邮箱",
    ]
    found = []
    text_lower = text.lower()
    for kw in tech_keywords:
        if kw.lower() in text_lower:
            found.append(kw)
    return found[:8]  # 最多8个标签

def _next_id() -> str:
    """生成知识ID"""
    return str(hash(datetime.now().isoformat()) % 90000 + 10000)

def _sanitize_title(title: str) -> str:
    """将标题转为文件名友好格式"""
    sanitized = re.sub(r'[<>:"/\\|?*]', '', title)
    return sanitized.strip()[:50]

def _collect_search_dirs(scope: str = "all", ktype: str = None) -> list:
    """收集需要搜索的目录列表（DRY，供 list / rg / index 共用）"""
    dirs = []
    if scope in ("all", "global", "all_projects"):
        for t, d in DIRS.items():
            if ktype and t != ktype:
                continue
            dirs.append((d, "global", t))
    if scope == "project":
        proj_dirs = get_project_knowledge_dirs()
        for t, d in proj_dirs.items():
            if ktype and t != ktype:
                continue
            dirs.append((d, "project", t))
    elif scope == "all":
        proj_dirs = get_project_knowledge_dirs()
        for t, d in proj_dirs.items():
            if ktype and t != ktype:
                continue
            dirs.append((d, "project", t))
    elif scope == "all_projects":
        all_proj = get_all_project_knowledge_dirs()
        dirs.extend(all_proj)
    return dirs


def _has_rg() -> bool:
    """检查 ripgrep 是否可用"""
    try:
        subprocess.run(["rg", "--version"], capture_output=True, check=True)
        return True
    except (FileNotFoundError, subprocess.CalledProcessError):
        return False


def _search_with_rg(keywords: list, search_dirs: list) -> set:
    """使用 ripgrep 搜索文件路径，返回匹配的文件路径集合"""
    if not search_dirs or not keywords:
        return set()

    query = " ".join(keywords)
    # 收集所有有效目录
    dir_paths = [str(d[0]) for d in search_dirs if d[0] and d[0].exists()]
    if not dir_paths:
        return set()

    try:
        result = subprocess.run(
            ["rg", "-il", "--", query] + dir_paths,
            capture_output=True, timeout=30
        )
        if result.returncode not in (0, 1):  # 0=匹配到, 1=未匹配到
            return set()
        # rg 输出 UTF-8，Windows 需要用 utf-8 解码
        stdout = result.stdout.decode('utf-8', errors='replace')
        matched = set()
        for line in stdout.strip().split("\n"):
            line = line.strip()
            if line:
                matched.add(os.path.normpath(line))
        return matched
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return set()


# ====== 搜索索引缓存 ======

INDEX_FILE = ALIB_ROOT / "search_index.json"


def _build_search_index(search_dirs: list) -> dict:
    """扫描文件构建搜索索引"""
    entries = {}
    for directory, scope_name, type_name in search_dirs:
        if not directory or not directory.exists():
            continue
        for f in directory.glob("*.md"):
            try:
                stat = f.stat()
                content = f.read_text(encoding='utf-8')
            except:
                continue

            # 解析 frontmatter
            title = f.stem
            desc = ""
            tags = ""
            body_start = content
            if content.startswith("---"):
                parts = content.split("---", 2)
                if len(parts) >= 3:
                    for line in parts[1].strip().split("\n"):
                        if ":" in line:
                            k, v = line.split(":", 1)
                            v = v.strip().strip('"')
                            if k.strip() == "name":
                                title = v
                            elif k.strip() == "description":
                                desc = v
                            elif k.strip() == "tags":
                                tags = v
                    body_start = parts[2][:500]

            key = os.path.normpath(str(f))
            entries[key] = {
                "path": key,
                "title": title,
                "description": desc,
                "tags": tags,
                "type": type_name,
                "scope": scope_name,
                "mtime": stat.st_mtime,
                "preview": body_start[:200].strip(),
            }
    return entries


def _load_search_index(search_dirs: list) -> dict:
    """加载搜索索引，过期则重建"""
    # 确保索引目录存在
    INDEX_FILE.parent.mkdir(parents=True, exist_ok=True)

    index = {}
    if INDEX_FILE.exists():
        try:
            data = json.loads(INDEX_FILE.read_text(encoding='utf-8'))
            index = data.get("entries", {})
        except:
            index = {}

    # 检查是否有文件变更
    need_rebuild = False
    for directory, _, _ in search_dirs:
        if not directory or not directory.exists():
            continue
        for f in directory.glob("*.md"):
            key = os.path.normpath(str(f))
            entry = index.get(key)
            if entry is None or entry.get("mtime", 0) != f.stat().st_mtime:
                need_rebuild = True
                break
        if need_rebuild:
            break

    # 也检查是否有文件被删除
    if not need_rebuild:
        indexed_paths = set(index.keys())
        actual_paths = set()
        for directory, _, _ in search_dirs:
            if directory and directory.exists():
                for f in directory.glob("*.md"):
                    actual_paths.add(os.path.normpath(str(f)))
        if indexed_paths - actual_paths:
            need_rebuild = True

    if need_rebuild:
        index = _build_search_index(search_dirs)
        INDEX_FILE.write_text(
            json.dumps({"entries": index}, ensure_ascii=False, indent=2),
            encoding='utf-8'
        )

    return index


def list_knowledge(ktype: str = None, scope: str = "all") -> List[dict]:
    """列出知识条目

    Args:
        ktype: 过滤类型 (solution/pattern/retro) 或 None 表示全部
        scope: "all" | "project" | "global" | "all_projects"

    Returns:
        知识条目列表
    """
    ensure_dirs()
    search_dirs = _collect_search_dirs(scope=scope, ktype=ktype)
    index = _load_search_index(search_dirs)

    results = []
    for directory, scope_name, type_name in search_dirs:
        if not directory or not directory.exists():
            continue
        for f in sorted(directory.glob("*.md"), reverse=True):
            key = os.path.normpath(str(f))
            entry = index.get(key, {})

            # 从文件名解析显示标题
            title = entry.get("title", "") or f.stem
            match = re.match(r'\d{8}[-\.]?(.+?)-\d{4,}', f.stem)
            display_title = match.group(1) if match else title

            results.append({
                "path": str(f),
                "title": display_title,
                "type": entry.get("type", type_name),
                "scope": entry.get("scope", scope_name),
                "description": entry.get("description", ""),
                "tags": entry.get("tags", ""),
                "mtime": entry.get("mtime", f.stat().st_mtime),
                "preview": entry.get("preview", ""),
            })

    return results


def search_knowledge(keywords: List[str], scope: str = "all", ktype: str = None) -> List[dict]:
    """搜索知识（三层加速：文件名 → rg → 索引）

    Args:
        keywords: 搜索关键词列表
        scope: "all" | "project" | "global" | "all_projects"
        ktype: 过滤类型

    Returns:
        匹配的知识条目列表
    """
    all_items = list_knowledge(ktype=ktype, scope=scope)
    if not keywords:
        return all_items

    query = " ".join(keywords).lower()

    # 第1层：文件名快速通道
    filename_matches = []
    remaining = []
    for item in all_items:
        if query in item["title"].lower():
            filename_matches.append(item)
        else:
            remaining.append(item)

    if not remaining:
        return filename_matches

    # 第2层：ripgrep 后端
    search_dirs = _collect_search_dirs(scope=scope, ktype=ktype)
    rg_matched = _search_with_rg(keywords, search_dirs)
    if rg_matched:
        content_matches = []
        for item in remaining:
            if os.path.normpath(item["path"]) in rg_matched:
                content_matches.append(item)
        return filename_matches + content_matches

    # 第3层：从索引缓存搜索（fallback）
    index = _load_search_index(search_dirs)
    content_matches = []
    for item in remaining:
        key = os.path.normpath(item["path"])
        entry = index.get(key, {})
        # 搜索 title + description + tags + preview
        haystack = " ".join([
            entry.get("title", ""),
            entry.get("description", ""),
            entry.get("tags", ""),
            entry.get("preview", ""),
        ]).lower()
        if query in haystack:
            content_matches.append(item)

    return filename_matches + content_matches


def get_knowledge_detail(filepath: str) -> dict:
    """获取知识详情"""
    path = Path(filepath)
    if not path.exists():
        return None

    content = path.read_text(encoding='utf-8')

    # 解析 frontmatter
    meta = {}
    body = content
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            fm_lines = parts[1].strip().split("\n")
            for line in fm_lines:
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip().strip('"')
            body = parts[2].strip()

    return {
        "path": str(path),
        "title": meta.get("name", path.stem),
        "type": meta.get("type", "solution"),
        "tags": meta.get("tags", ""),
        "created": meta.get("created", ""),
        "description": meta.get("description", ""),
        "body": body,
        "size": path.stat().st_size,
        "mtime": path.stat().st_mtime,
    }


def get_recent_knowledge(limit: int = 10, scope: str = "all") -> List[dict]:
    """获取最近知识"""
    all_items = list_knowledge(scope=scope)
    all_items.sort(key=lambda x: x["mtime"], reverse=True)
    return all_items[:limit]


def _invalidate_index():
    """使搜索索引失效"""
    if INDEX_FILE.exists():
        INDEX_FILE.unlink()


def delete_knowledge(filepath: str) -> dict:
    """删除知识"""
    path = Path(filepath)
    if not path.exists():
        return {"status": "error", "message": f"文件不存在: {filepath}"}
    os.unlink(path)
    _invalidate_index()
    return {"status": "ok", "file": filepath}

def create_knowledge(title: str, content: str, ktype: str = "solution", tags: list = None) -> dict:
    """创建知识条目

    Args:
        title: 标题
        content: 内容（markdown格式）
        ktype: 类型 (solution/pattern/retro)
        tags: 标签列表

    Returns:
        创建结果
    """
    ensure_dirs()
    now = datetime.now()
    date_str = now.strftime("%Y%m%d")
    kid = _next_id()

    # 智能提取标签
    if tags is None:
        tags = _extract_tags(content, title)

    # 从内容中提取描述
    desc = title
    for line in content.split("\n"):
        line = line.strip()
        if line and not line.startswith("#") and not line.startswith("-") and len(line) > 5:
            desc = line[:80]
            break

    # 构建文件名
    safe_title = _sanitize_title(title)
    filename = f"{date_str}-{safe_title}-{kid}.md"

    # 确定保存目录
    scope = "global"
    proj = get_project_root()
    if proj and proj != ALIB_ROOT:
        save_dir = proj / ktype + "s"  # solution/s -> solutions
    else:
        save_dir = DIRS.get(ktype + "s", DIRS["solutions"])

    save_dir.mkdir(parents=True, exist_ok=True)
    filepath = save_dir / filename

    # 构建 frontmatter + 内容
    tags_str = ", ".join(tags) if tags else ""
    if ktype == "solution":
        full_content = f"""---
name: {title}
description: {desc}
type: solution
tags: {tags_str}
created: {date_str}
---

# {title}

{content}
"""
    elif ktype == "pattern":
        full_content = f"""---
name: {title}
description: {desc}
type: pattern
tags: {tags_str}
created: {date_str}
---

# {title}

## 模式描述

{content}

## 适用场景

## 实现方式

## 优缺点分析

## 相关资源
"""
    elif ktype == "retro":
        full_content = f"""---
name: {title}
description: {desc}
type: retro
tags: {tags_str}
created: {date_str}
---

# {title}

## 背景

## 过程

## 经验教训

## 改进建议

{content}
"""
    else:
        full_content = content

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(full_content)

    _invalidate_index()

    return {
        "status": "ok",
        "file": str(filepath),
        "title": title,
        "type": ktype,
        "tags": tags,
    }

def promote_to_global(filepath: str) -> dict:
    """将项目知识晋升到全局

    Args:
        filepath: 知识文件路径

    Returns:
        晋升结果
    """
    src = Path(filepath)
    if not src.exists():
        return {"status": "error", "message": f"文件不存在: {filepath}"}

    dest_dir = DIRS["solutions"]
    # 按类型放入对应目录
    content = src.read_text(encoding='utf-8')
    if "type: pattern" in content:
        dest_dir = DIRS["patterns"]
    elif "type: retro" in content:
        dest_dir = DIRS["retros"]

    dest = dest_dir / src.name
    shutil.copy2(src, dest)

    return {
        "status": "ok",
        "source": str(src),
        "dest": str(dest),
    }

def get_stats() -> dict:
    """获取知识库统计"""
    ensure_dirs()
    stats = {"global": {}, "project": {}}

    for scope_name, dirs in [("global", DIRS), ("project", get_project_knowledge_dirs())]:
        for ktype, directory in dirs.items():
            if not directory or not directory.exists():
                continue
            count = len(list(directory.glob("*.md")))
            stats[scope_name][ktype] = count

    return stats

def health_check() -> List[str]:
    """健康检查"""
    issues = []
    ensure_dirs()

    for name, d in DIRS.items():
        if not d.exists():
            issues.append(f"目录缺失: {d}")
        elif not os.access(str(d), os.W_OK):
            issues.append(f"目录不可写: {d}")

    proj = get_project_root()
    if proj:
        proj_dirs = get_project_knowledge_dirs()
        for name, d in proj_dirs.items():
            if not d.exists():
                issues.append(f"项目目录缺失: {d}")

    return issues

def clean_tmp():
    """清理临时文件"""
    tmp_dir = DIRS["tmp"]
    if tmp_dir.exists():
        count = 0
        for f in tmp_dir.iterdir():
            if f.is_file():
                f.unlink()
                count += 1
        return count
    return 0

def maintain():
    """维护知识库（清理空文件、更新索引）"""
    cleaned = 0
    for scope_name, dirs in [("global", DIRS), ("project", get_project_knowledge_dirs())]:
        for ktype, directory in dirs.items():
            if not directory or not directory.exists():
                continue
            for f in directory.glob("*.md"):
                if f.stat().st_size == 0:
                    f.unlink()
                    cleaned += 1
    return cleaned
