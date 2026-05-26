"""alib CLI 入口"""

import sys
import os
import json
import click
import subprocess
from pathlib import Path
from datetime import datetime

# ====== Windows 终端编码修复 ======
if sys.platform == "win32":
    # 设置控制台为 UTF-8 代码页
    try:
        subprocess.run(["chcp", "65001"], shell=True, capture_output=True)
    except:
        pass
    # stdout 强制 UTF-8 编码
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        # Python < 3.7 fallback
        import io
        if hasattr(sys.stdout, 'buffer'):
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from . import __version__
from .knowledge import (
    search_knowledge,
    create_knowledge,
    promote_to_global,
    get_stats,
    health_check as hc,
    clean_tmp,
    maintain,
    list_knowledge,
    discover_all_projects,
    DIRS,
)


SUBCOMMANDS = {"ai", "new", "promote", "health", "summary", "clean", "ls", "init", "maintain", "help", "version", "show", "recent", "edit", "delete", "rm", "vault"}


@click.command(context_settings=dict(ignore_unknown_options=True, allow_extra_args=True))
@click.option("-p", "scope_p", is_flag=True, help="仅搜索项目知识库")
@click.option("-g", "scope_g", is_flag=True, help="仅搜索全局知识库")
@click.option("-a", "--all-projects", "scope_a", is_flag=True, help="跨所有项目搜索")
@click.option("-v", "--version", "show_version", is_flag=True, help="显示版本")
@click.pass_context
def cli(ctx, scope_p, scope_g, scope_a, show_version):
    """alib - 个人 AI 知识管理系统

    用法:
        alib 关键词            搜索知识（最常用）
        alib -a 关键词         跨所有项目搜索
        alib show 关键词       查看知识全文
        alib recent            最近知识
        alib ai "问题|方案"    AI创建知识
        alib new 标题          快速创建知识
        alib edit 关键词       编辑知识（记事本）
        alib delete 关键词     删除知识（需确认）
        alib promote           晋升到全局
        alib ls                列出知识
        alib ls -a             列出所有项目知识
        alib summary           知识库统计
        alib health            健康检查
        alib init              注册项目
        alib clean             清理临时文件
        alib --version         显示版本
    """
    if show_version:
        click.echo(f"alib v{__version__}")
        return

    # 确定搜索范围并存入 context 供子命令使用
    scope = "all"
    if scope_a:
        scope = "all_projects"
    elif scope_p:
        scope = "project"
    elif scope_g:
        scope = "global"
    ctx.meta["alib_scope"] = scope

    args = ctx.args
    if not args:
        click.echo(cli.get_help(ctx))
        return

    # 检查第一个参数是否是子命令
    cmd = args[0].lower()

    if cmd in SUBCOMMANDS:
        sub_args = list(args[1:])
        _run_subcommand(cmd, sub_args, ctx)
    else:
        # 关键词搜索
        keywords = list(args)
        results = search_knowledge(keywords, scope=scope)
        _display_search_results(results, keywords)


def _run_subcommand(cmd: str, args: list, ctx=None):
    """运行子命令"""
    scope = (ctx.meta.get("alib_scope", "all") if ctx else "all")
    if cmd == "ai":
        cmd_ai(args)
    elif cmd == "new":
        cmd_new(args)
    elif cmd == "promote":
        cmd_promote(args)
    elif cmd == "health":
        cmd_health()
    elif cmd == "summary":
        cmd_summary()
    elif cmd == "clean":
        cmd_clean()
    elif cmd == "ls":
        cmd_ls(args, scope=scope)
    elif cmd == "init":
        cmd_init()
    elif cmd == "maintain":
        cmd_maintain(args)
    elif cmd == "help":
        click.echo(cli.get_help(click.get_current_context()))
    elif cmd == "show":
        cmd_show(args, scope)
    elif cmd == "recent":
        cmd_recent(args, scope)
    elif cmd == "edit":
        cmd_edit(args)
    elif cmd in ("delete", "rm"):
        cmd_delete(args, scope)
    elif cmd == "vault":
        cmd_vault(args)
    else:
        click.echo(f"未知命令: {cmd}", err=True)


def cmd_ai(args):
    """AI 自动创建知识"""
    import re
    text = " ".join(args)
    ktype = "solution"
    from_file = None
    clean_args = []

    i = 0
    while i < len(args):
        if args[i] in ("-t", "--type"):
            if i + 1 < len(args) and args[i+1] in ("solution", "pattern", "retro"):
                ktype = args[i+1]
                i += 2
                continue
        elif args[i] == "--from-file":
            if i + 1 < len(args):
                from_file = args[i+1]
                i += 2
                continue
        clean_args.append(args[i])
        i += 1

    text = " ".join(clean_args)

    if from_file:
        try:
            text = Path(from_file).read_text(encoding='utf-8')
        except Exception as e:
            click.echo(f"[ERR] 读取文件失败: {e}", err=True)
            return

    if not text:
        click.echo("[ERR] 请输入内容", err=True)
        return

    # JSON 格式
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            problem = data.get("problem", "")
            solution = data.get("solution", "")
            tags = data.get("tags", "").split(",") if data.get("tags") else None
            title = problem
            content = f"## 问题\n\n{problem}\n\n## 方案\n\n{solution}"
            _do_create(title, content, ktype, tags)
            return
    except json.JSONDecodeError:
        pass

    # 管道格式
    if "|" in text:
        parts = [p.strip() for p in text.split("|")]
        title = parts[0]
        if ktype == "solution":
            content = f"## 问题\n\n{parts[0]}\n\n## 方案\n\n{parts[1]}" if len(parts) >= 2 else parts[0]
            if len(parts) >= 3:
                content += f"\n\n## 补充\n\n{' '.join(parts[2:])}"
        elif ktype == "pattern":
            content = f"## 描述\n\n{' '.join(parts)}"
        else:
            content = " ".join(parts)
    else:
        title = text
        content = text

    _do_create(title, content, ktype)


def cmd_new(args):
    """快速创建知识"""
    title_parts = []
    ktype = "solution"
    interactive = False

    i = 0
    while i < len(args):
        if args[i] in ("-t", "--type"):
            if i + 1 < len(args) and args[i+1] in ("solution", "pattern", "retro"):
                ktype = args[i+1]
                i += 2
                continue
        elif args[i] == "-i":
            interactive = True
            i += 1
            continue
        title_parts.append(args[i])
        i += 1

    title_str = " ".join(title_parts)

    if interactive:
        click.echo(f"创建 {ktype}: {title_str}")
        click.echo("请输入内容（Ctrl+Z 结束，Windows）:")
        content_lines = []
        try:
            for line in sys.stdin:
                content_lines.append(line)
        except KeyboardInterrupt:
            pass
        content = "".join(content_lines)
        if not content.strip():
            click.echo("[ERR] 内容不能为空", err=True)
            return
    else:
        content = title_str

    _do_create(title_str, content, ktype)


def cmd_promote(args):
    """晋升到全局"""
    filepath = args[0] if args else None
    if filepath:
        result = promote_to_global(filepath)
    else:
        from .knowledge import get_project_knowledge_dirs
        dirs = get_project_knowledge_dirs()
        candidates = []
        for d in dirs.values():
            if d and d.exists():
                for f in d.glob("*.md"):
                    candidates.append(f)
        if not candidates:
            click.echo("[ERR] 项目知识库中没有可晋升的文件", err=True)
            return
        filepath = str(max(candidates, key=lambda f: f.stat().st_mtime))
        result = promote_to_global(filepath)

    if result["status"] == "ok":
        click.echo("[OK] 已晋升到全局知识库")
        click.echo(f"  Source: {result['source']}")
        click.echo(f"  Dest:   {result['dest']}")
    else:
        click.echo(f"[ERR] {result['message']}", err=True)


def cmd_health():
    """健康检查"""
    issues = hc()
    if not issues:
        click.echo("[OK] 知识库状态正常")
    else:
        click.echo(f"[WARN] 发现 {len(issues)} 个问题:")
        for issue in issues:
            click.echo(f"  - {issue}")


def cmd_summary():
    """知识库统计"""
    stats = get_stats()
    click.echo("知识库统计:")
    for scope_name in ["global", "project"]:
        click.echo(f"  [{scope_name}]")
        dirs = stats.get(scope_name, {})
        has_items = False
        for ktype, count in sorted(dirs.items()):
            if ktype == "tmp":
                continue
            has_items = True
            click.echo(f"    {ktype}: {count} 条")
        if not has_items:
            click.echo("    (空)")

    # 跨项目统计
    from .knowledge import discover_all_projects
    all_projs = discover_all_projects()
    if all_projs:
        click.echo(f"\n  发现 {len(all_projs)} 个项目知识库:")
        for proj in all_projs:
            total = 0
            for d in proj["dirs"].values():
                if d.exists():
                    total += len(list(d.glob("*.md")))
            click.echo(f"    - {proj['name']}: {total} 条")
    total = sum(stats.get("global", {}).values()) + sum(stats.get("project", {}).values())
    click.echo(f"  总计: {total} 条")


def cmd_clean():
    """清理临时文件"""
    count = clean_tmp()
    click.echo(f"[OK] 已清理 {count} 个临时文件")


def cmd_ls(args, scope="all"):
    """列出知识库"""
    ktype = None
    for i, a in enumerate(args):
        if a in ("-t", "--type") and i + 1 < len(args):
            ktype = args[i+1]

    results = list_knowledge(ktype=ktype, scope=scope)
    if not results:
        click.echo("知识库为空")
        return
    for item in results:
        scope_tag = _scope_tag(item["scope"])
        type_tag = {"solutions": "[S]", "patterns": "[P]", "retros": "[R]"}.get(item["type"], "[?]")
        date_str = datetime.fromtimestamp(item["mtime"]).strftime("%m-%d") if item.get("mtime") else ""
        desc = f" - {item['description']}" if item.get("description") else ""
        click.echo(f"  {scope_tag}{type_tag} {item['title']}{desc}  ({date_str})")


def cmd_show(args, scope="all"):
    """查看知识详情"""
    from .knowledge import search_knowledge, get_knowledge_detail
    if not args:
        click.echo("用法: alib show <关键词>")
        return

    keywords = list(args)
    results = search_knowledge(keywords, scope=scope)

    if not results:
        click.echo(f"未找到包含 \"{' '.join(keywords)}\" 的知识")
        return

    if len(results) > 1:
        click.echo(f"找到 {len(results)} 条，请指定更精确的关键词或选择编号:")
        for i, item in enumerate(results, 1):
            scope_tag = _scope_tag(item["scope"])
            type_tag = {"solutions": "[S]", "patterns": "[P]", "retros": "[R]"}.get(item["type"], "[?]")
            click.echo(f"  {i}. {scope_tag}{type_tag} {item['title']}")
        return

    # 唯一结果，展示详情
    detail = get_knowledge_detail(results[0]["path"])
    if not detail:
        click.echo("[ERR] 无法读取知识文件")
        return

    type_tag = {"solutions": "方案", "patterns": "模式", "retros": "复盘"}.get(detail["type"], "知识")
    click.echo("─" * 40)
    click.echo(f"  {detail['title']}")
    click.echo(f"  类型: {type_tag}  |  标签: {detail['tags']}  |  创建: {detail['created']}")
    click.echo(f"  路径: {detail['path']}")
    click.echo("─" * 40)
    click.echo("")
    # 跳过 frontmatter 显示正文
    body = detail["body"]
    # 去除开头的 # 标题行
    lines = body.split("\n")
    display_lines = []
    for line in lines:
        if line.startswith("# ") and detail["title"] in line:
            continue
        display_lines.append(line)
    click.echo("\n".join(display_lines).strip())


def cmd_recent(args, scope="all"):
    """查看最近知识"""
    from .knowledge import get_recent_knowledge
    limit = 10
    for i, a in enumerate(args):
        if a in ("-n",) and i + 1 < len(args):
            try:
                limit = int(args[i+1])
            except:
                pass

    results = get_recent_knowledge(limit=limit, scope=scope)
    if not results:
        click.echo("知识库为空")
        return

    click.echo(f"最近 {len(results)} 条知识:")
    for item in results:
        scope_tag = _scope_tag(item["scope"])
        type_tag = {"solutions": "[S]", "patterns": "[P]", "retros": "[R]"}.get(item["type"], "[?]")
        date_str = datetime.fromtimestamp(item["mtime"]).strftime("%Y-%m-%d %H:%M")
        desc = f" - {item['description']}" if item.get("description") else ""
        click.echo(f"  {scope_tag}{type_tag} {item['title']}{desc}")
        click.echo(f"     {date_str}")
        click.echo()


def cmd_edit(args):
    """编辑知识（打开文件路径，用记事本编辑）"""
    from .knowledge import search_knowledge, get_knowledge_detail
    if not args:
        click.echo("用法: alib edit <关键词>")
        return

    results = search_knowledge(list(args))
    if not results:
        click.echo(f"未找到包含 \"{' '.join(args)}\" 的知识")
        return

    if len(results) > 1:
        click.echo(f"找到 {len(results)} 条，请指定更精确的关键词:")
        for item in results:
            scope_tag = _scope_tag(item["scope"])
            click.echo(f"  {scope_tag} {item['title']}")
            click.echo(f"     {item['path']}")
        return

    filepath = results[0]["path"]
    click.echo(f"打开: {filepath}")
    os.system(f'notepad "{filepath}"')


def cmd_delete(args, scope="all"):
    """删除知识"""
    from .knowledge import search_knowledge, delete_knowledge
    if not args:
        click.echo("用法: alib delete <关键词>")
        return

    results = search_knowledge(list(args), scope=scope)
    if not results:
        click.echo(f"未找到包含 \"{' '.join(args)}\" 的知识")
        return

    # 多条结果 → 编号选择
    if len(results) > 1:
        click.echo(f"找到 {len(results)} 条，选择要删除的编号:")
        for i, item in enumerate(results, 1):
            scope_tag = _scope_tag(item["scope"])
            type_tag = {"solutions": "[S]", "patterns": "[P]", "retros": "[R]"}.get(item["type"], "[?]")
            click.echo(f"  {i}. {scope_tag}{type_tag} {item['title']}")
        click.echo(f"  0. 取消")
        click.echo(f"输入编号 (0-{len(results)}): ", nl=False)
        try:
            choice = sys.stdin.readline().strip()
        except:
            choice = "0"
        if not choice.isdigit() or int(choice) not in range(1, len(results) + 1):
            click.echo("[取消]")
            return
        item = results[int(choice) - 1]
    else:
        item = results[0]

    # 确认删除
    click.echo(f"确定删除?")
    click.echo(f"  {item['title']}")
    click.echo(f"  {item['path']}")
    click.echo(f"输入 y 确认删除 (其他取消): ", nl=False)
    try:
        confirm = sys.stdin.readline().strip().lower()
    except:
        confirm = ""

    if confirm != "y":
        click.echo("[取消]")
        return

    result = delete_knowledge(item["path"])
    if result["status"] == "ok":
        click.echo(f"[OK] 已删除: {item['title']}")
    else:
        click.echo(f"[ERR] {result['message']}")


def _register_project(cwd: Path):
    """注册项目到 projects.json"""
    import datetime
    projects_file = Path.home() / ".claude" / "alib" / "projects.json"
    if projects_file.exists():
        try:
            data = json.loads(projects_file.read_text(encoding='utf-8'))
        except:
            data = {"projects": []}
    else:
        data = {"projects": []}

    # 检查是否已注册
    cwd_str = str(cwd)
    for p in data["projects"]:
        if os.path.normpath(p["path"]) == os.path.normpath(cwd_str):
            return  # 已注册

    data["projects"].append({
        "path": cwd_str,
        "name": cwd.name,
        "registered": datetime.date.today().strftime("%Y-%m-%d"),
    })
    projects_file.parent.mkdir(parents=True, exist_ok=True)
    projects_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def cmd_init():
    """初始化项目知识库"""
    from .knowledge import get_project_root
    cwd = Path.cwd()
    proj = get_project_root()

    if proj:
        _register_project(cwd)
        click.echo(f"[OK] 项目知识库已存在: {proj}")
        return

    alib_dir = cwd / ".claude" / "alib"
    for sub in ["solutions", "patterns", "retros", "tmp"]:
        (alib_dir / sub).mkdir(parents=True, exist_ok=True)
    _register_project(cwd)
    click.echo(f"[OK] 项目知识库已初始化: {alib_dir}")


def _collect_vault_entries():
    """收集所有知识目录，用于创建 Obsidian vault

    Returns:
        [(显示名称, 实际路径), ...]
    """
    entries = []

    # 全局知识
    type_names = {"solutions": "方案", "patterns": "模式", "retros": "复盘"}
    idx = 0
    for t, d in DIRS.items():
        display = type_names.get(t)
        if not display or not d.exists():
            continue
        if any(d.iterdir()):
            entries.append((f"{idx:02d}-全局-{display}", d))
            idx += 1

    # 项目知识
    proj_idx = 0
    projects = discover_all_projects()
    for proj in projects:
        for t, d in proj["dirs"].items():
            display = type_names.get(t, t)
            if not d.exists():
                continue
            if any(d.iterdir()) or t != "retros":
                entries.append((f"{proj_idx:02d}-{proj['name']}-{display}", d))
        proj_idx += 1

    return entries


def cmd_vault(args):
    """管理 Obsidian 虚拟目录

    用法:
        alib vault create <路径>   创建 Obsidian vault（目录联接）
        alib vault update          刷新（新增项目后重新生成）
        alib vault remove          删除虚拟目录
    """
    vault_file = Path.home() / ".claude" / "alib" / "vault.json"

    if not args:
        click.echo("用法: alib vault create <路径> | update | remove")
        return

    action = args[0].lower()

    if action == "create":
        if len(args) < 2:
            click.echo("用法: alib vault create <路径>")
            return
        vault_path = Path(args[1]).resolve()
        if vault_path.exists():
            click.echo(f"[ERR] 路径已存在: {vault_path}")
            return

        vault_path.mkdir(parents=True)
        entries = _collect_vault_entries()

        for name, target in entries:
            link_path = vault_path / name
            target_abs = target.resolve()
            if sys.platform == "win32":
                subprocess.run(
                    ["mklink", "/J", str(link_path), str(target_abs)],
                    shell=True, capture_output=True
                )
            else:
                link_path.symlink_to(target_abs, target_is_directory=True)
            click.echo(f"  {name}  →  {target_abs}")

        # 保存配置
        vault_file.parent.mkdir(parents=True, exist_ok=True)
        vault_file.write_text(json.dumps({
            "path": str(vault_path),
            "count": len(entries),
        }, ensure_ascii=False, indent=2), encoding='utf-8')

        click.echo(f"\n[OK] Obsidian vault 已创建: {vault_path}")
        click.echo(f"在 Obsidian 中打开该文件夹即可管理 alib 知识库")

    elif action == "update":
        if not vault_file.exists():
            click.echo("[ERR] 没有找到 vault 配置，请先执行 alib vault create")
            return
        config = json.loads(vault_file.read_text(encoding='utf-8'))
        vault_path = Path(config["path"])
        if not vault_path.exists():
            click.echo(f"[ERR] vault 目录不存在: {vault_path}")
            return

        # 删除旧的 junction
        for item in vault_path.iterdir():
            if item.is_dir():
                try:
                    if sys.platform == "win32":
                        subprocess.run(["rmdir", str(item)], shell=True, capture_output=True)
                    else:
                        item.unlink()
                except:
                    pass

        # 重建
        entries = _collect_vault_entries()
        for name, target in entries:
            link_path = vault_path / name
            target_abs = target.resolve()
            if sys.platform == "win32":
                subprocess.run(
                    ["mklink", "/J", str(link_path), str(target_abs)],
                    shell=True, capture_output=True
                )
            else:
                link_path.symlink_to(target_abs, target_is_directory=True)
            click.echo(f"  {name}  →  {target_abs}")

        config["count"] = len(entries)
        vault_file.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding='utf-8')
        click.echo(f"\n[OK] vault 已更新，共 {len(entries)} 个目录")

    elif action == "remove":
        if not vault_file.exists():
            click.echo("[ERR] 没有找到 vault 配置")
            return
        config = json.loads(vault_file.read_text(encoding='utf-8'))
        vault_path = Path(config["path"])
        if vault_path.exists():
            for item in vault_path.iterdir():
                if item.is_dir():
                    try:
                        if sys.platform == "win32":
                            subprocess.run(["rmdir", str(item)], shell=True, capture_output=True)
                        else:
                            import shutil
                            shutil.rmtree(item)
                    except:
                        pass
            vault_path.rmdir()
        vault_file.unlink()
        click.echo(f"[OK] vault 已删除: {config['path']}")

    else:
        click.echo(f"未知操作: {action}，支持: create / update / remove")


def cmd_maintain(args):
    """维护知识库"""
    cleaned = maintain()
    click.echo(f"[OK] 维护完成，清理了 {cleaned} 个空文件")


# ====== 辅助函数 ======

def _do_create(title: str, content: str, ktype: str = "solution", tags: list = None):
    result = create_knowledge(title, content, ktype, tags)
    if result["status"] == "ok":
        click.echo(f"[OK] {result['type']} document created")
        click.echo(f"  File: {result['file']}")
        if result.get("tags"):
            click.echo(f"  Tags: {', '.join(result['tags'])}")
    else:
        click.echo(f"[ERR] {result}", err=True)


def _scope_tag(scope: str) -> str:
    """格式化 scope 标签"""
    if scope == "global":
        return "[G]"
    if scope.startswith("project:"):
        proj_name = scope.split(":", 1)[1]
        return f"[{proj_name}]"
    return "[P]"

def _suggest_alternatives(query: str):
    """搜索无结果时，给出建议"""
    from .knowledge import list_knowledge
    all_items = list_knowledge(scope="all")

    # 收集所有标签
    all_tags = set()
    for item in all_items:
        try:
            with open(item["path"], 'r', encoding='utf-8') as f:
                content = f.read()
            # 提取 tags 行
            for line in content.split("\n"):
                if line.startswith("tags:"):
                    for tag in line.split(":", 1)[1].split(","):
                        tag = tag.strip().strip('"').strip("'")
                        if tag:
                            all_tags.add(tag)
        except:
            pass

    if all_tags:
        # 找出与查询词相关的标签
        query_lower = query.lower()
        related = [t for t in sorted(all_tags) if any(c in t.lower() for c in query_lower if len(c) > 1)]
        if related:
            click.echo(f"\n试试这些标签: {' '.join(related)}")

    # 显示可用的命令提示
    click.echo(f"\n提示: 可用 alib ls 查看所有知识")
    click.echo(f"      可用 alib -a <关键词> 跨项目搜索")


def _display_search_results(results: list, keywords: tuple):
    if not results:
        click.echo(f"未找到包含 \"{' '.join(keywords)}\" 的知识条目")
        _suggest_alternatives(" ".join(keywords))
        return
    click.echo(f"找到 {len(results)} 条结果:")
    for item in results:
        scope_tag = _scope_tag(item["scope"])
        type_tag = {"solutions": "[S]", "patterns": "[P]", "retros": "[R]"}.get(item["type"], "[?]")
        desc = f" - {item['description']}" if item.get("description") else ""
        try:
            with open(item["path"], 'r', encoding='utf-8') as f:
                content = f.read()
            lines = content.split("\n")
            snippet = ""
            query = " ".join(keywords)
            for i, line in enumerate(lines):
                if query.lower() in line.lower() and not line.startswith("---"):
                    snippet = line.strip()[:120]
                    break
            if snippet:
                snippet = f"\n    -> {snippet}"
        except:
            snippet = ""
        click.echo(f"\n  {scope_tag}{type_tag} {item['title']}{desc}{snippet}")
        click.echo(f"     {item['path']}")


main = cli

if __name__ == "__main__":
    cli()
