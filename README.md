# alib — 个人 AI 知识管理系统

**文件即知识，AI 原生读写，跨项目搜索**

alib 是一个面向开发者的本地知识管理 CLI，专为 AI 编程时代设计。你的经验以 Markdown 文件形式保存在本地，AI 可以自动读写，跨所有项目搜索。

```bash
pip install alib

alib ai "CORS跨域问题|使用@CrossOrigin注解配置允许域名"
alib cors                # 下次直接搜到
```

---

## 快速开始

```bash
# 安装后直接搜索
alib cors                # 搜索知识
alib ls                  # 列出所有知识

# 创建知识
alib ai "问题|解决方案"
alib new 标题             # 快速创建

# 查看与编辑
alib show 关键词          # 查看全文
alib edit 关键词          # 编辑（记事本）
alib delete 关键词        # 删除（需确认）

# 管理
alib summary             # 统计
alib recent              # 最近
alib health              # 健康检查
```

---

## 命令参考

### 搜索

| 命令 | 说明 |
|------|------|
| `alib 关键词` | 搜索当前项目 + 全局 |
| `alib -a 关键词` | 跨所有项目搜索 |
| `alib -g 关键词` | 仅搜索全局 |
| `alib -p 关键词` | 仅搜索当前项目 |
| `alib show 关键词` | 查看知识全文 |

### 创建

| 命令 | 说明 |
|------|------|
| `alib ai "问题\|方案"` | AI 自动创建知识 |
| `alib ai -t pattern "描述"` | 创建模式（pattern） |
| `alib ai -t retro "复盘"` | 创建复盘（retro） |
| `alib new 标题` | 快速创建 |
| `alib new -i 标题` | 交互式创建 |

### 管理

| 命令 | 说明 |
|------|------|
| `alib ls` | 列出知识 |
| `alib ls -a` | 列出所有项目知识 |
| `alib recent` | 最近知识 |
| `alib edit 关键词` | 编辑知识 |
| `alib delete 关键词` | 删除知识 |
| `alib promote` | 晋升项目知识到全局 |
| `alib summary` | 知识库统计 |
| `alib health` | 健康检查 |
| `alib clean` | 清理临时文件 |
| `alib init` | 注册当前项目 |

---

## 知识类型

alib 支持三种知识类型：

| 类型 | 标识 | 用途 | 搜索 |
|------|------|------|------|
| **Solution** | `[S]` | 问题修复、功能实现 | `alib 关键词` |
| **Pattern** | `[P]` | 设计模式、最佳实践 | `alib 关键词` |
| **Retro** | `[R]` | 项目复盘、经验教训 | `alib 关键词` |

创建时通过 `-t` 指定类型：

```bash
alib ai -t pattern "Redis缓存模式|缓存穿透解决方案"
alib ai -t retro "项目A复盘|数据库迁移经验总结"
```

---

## 跨项目搜索

alib 最大的特点是可以跨项目搜索知识。注册项目后，统一搜索：

```bash
# 在项目目录下注册
cd my-project
alib init

# 之后可以跨项目搜索
alib -a redis
```

搜索来源会清晰标识：

```
[G][S] Redis缓存方案                     ← 全局知识
[my-project][S] Redis集群搭建记录         ← 项目知识
```

---

## 与 AI 协作

alib 专为 AI 编程设计。将以下配置添加到 `.claude/CLAUDE.md`，AI 就能自动管理你的知识库：

```markdown
## alib 知识管理

搜索知识: alib 关键词
创建知识: alib ai "问题|解决方案"
```

AI 会在以下情况自动提示保存知识：
- 修复 Bug 后
- 完成功能实现后
- 做了架构决策后
- 排查出问题根因后

---

## 安装

### 从源码安装

```bash
git clone https://github.com/your/alib.git
cd alib
pip install .
```

### 依赖

- Python >= 3.8
- click >= 8.0
- ripgrep (可选，加速搜索)

---

## 数据存储

所有知识文件存储在 `~/.claude/alib/` 目录：

```
~/.claude/alib/
├── global/solutions/      # 全局方案
├── global/patterns/       # 全局模式
├── global/retros/         # 全局复盘
├── projects.json          # 项目注册中心
└── search_index.json      # 搜索索引缓存
```

每个项目的知识存储在项目自身的 `.claude/alib/` 目录中，跟随项目一起版本管理。

---

## Obsidian 集成

alib 的知识是 Markdown 文件，可以直接用 Obsidian 管理：

```bash
# 创建 Obsidian vault（目录联接，不复制文件）
alib vault create D:\my-alib-vault

# 项目变更后刷新
alib vault update

# 删除
alib vault remove
```

原理是用文件系统联接（Windows Junction / Linux Symlink）将各个知识目录映射到一个总目录下，Obsidian 打开这个目录即可看到全部知识，编辑实时生效。

```
my-alib-vault/
├── 00-全局-方案/      ──→ global/solutions
├── 01-全局-模式/      ──→ global/patterns
├── 02-项目A-方案/     ──→ projectA/.claude/alib/solutions
└── 03-项目B-方案/     ──→ projectB/.claude/alib/solutions
```

---

## License

MIT
