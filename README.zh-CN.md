# Project Memory OS (`pmos`)

> **零外部依赖、基于 Git 的项目记忆、跨设备交接、ADR 决策库与多 AI Agent 控制面（原生兼容 `AGENTS.md` + `SKILL.md` 标准）。**

[English](README.md) | [简体中文](README.zh-CN.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero%20(stdlib%20only)-brightgreen.svg)](pyproject.toml)

---

## 为什么做 Project Memory OS？

当你在**多台电脑（如 MacBook Air + Mac mini + 远程计算服务器）**之间切换，或隔了几周重新回到一个复杂代码库/科研课题，并同时使用多种 AI 编程助手（Claude Code、Codex CLI、Antigravity、Cursor、Copilot）时，最常遇到 4 个痛点：

1. **对话遗忘**：当初“为什么否决方案 A、选择方案 B”的推理只留在另一台电脑的旧聊天记录里。
2. **跨机混乱**：有人试图互拷 `~/.claude` / `~/.gemini` 数据库，导致配置损坏或隐私泄漏。
3. **文档腐烂与断链**：交接文档越写越长，旧图旧表混在目录里，Markdown 链接静默失效。
4. **误推泄密/大文件**：`.env`、私钥、Token 或几个 GB 的科研矩阵（`.h5ad` / `.rds` / `.parquet`）一不小心被推上公网 GitHub。

**`pmos`** 用 **纯 Python 3 标准库 + Git** 解决以上全部问题：零守护进程、零第三方依赖、不绑定单一 AI 工具，同时与主流开源生态（**`AGENTS.md`、`SKILL.md`、Beads、DVC、GitHub Spec Kit、Claude Code、Cursor**）无缝衔接。

---

## 5 层项目记忆架构

```mermaid
flowchart TB
    A["1. 项目宪法 (AGENTS.md)<br/>人工审批的硬规则、隐私与方法学护栏"] --> B["2. 三分钟上手地图 (docs/PROJECT_MAP.md)<br/>自动扫描技术栈、目录结构与复现入口"]
    B --> C["3. 有界交接状态 (docs/handoff/)<br/>CURRENT.md (<=180行) · TASKS.md · MILESTONES.md"]
    C --> D["4. 决策记忆库 (docs/decisions/ADR-*.md)<br/>记录“为什么选这个、为什么否决旧方案”"]
    D --> E["5. 自动化安全门禁 (.project_memory.json + scripts/)<br/>work_start · work_handoff · sync_index · pre-commit · doctor"]
```

---

## 30 秒极速上手

### 1. 直接从 GitHub 一键安装 `pmos`
```bash
# 推荐用 uv
uv tool install git+https://github.com/IKK1998/project-memory-os.git

# 或者 pipx / pip
pipx install git+https://github.com/IKK1998/project-memory-os.git
# pip install git+https://github.com/IKK1998/project-memory-os.git
```

### 2. 一键为本机所有 AI Agent 自动配置 Skill
```bash
pmos setup
```
自动检测并安装 `SKILL.md` 到本机已有的 Agent 目录（`~/.agents/skills`、`~/.gemini/config/skills`、`~/.claude/skills`、`~/.codex/skills`）。之后在任意项目里对 AI 说 **`开工`**、**`收工`**、**`初始化项目记忆`**、**`记录决策`** 即可直接触发标准化流程。

### 3. 直接读取 GitHub 仓库一键配置，或在本地项目初始化
```bash
# 方式 A：直接克隆任意 GitHub 仓库并自动扫描初始化全套控制面 + Claude/Cursor/CI 桥接
pmos bootstrap owner/repo --with claude,cursor,ci

# 方式 B：在已有项目根目录运行交互式向导（自动扫描技术栈并填充 PROJECT_MAP.md）
pmos init

# 方式 C：私有科研 / 生信 / ML 课题（10 MB 限制、禁推公网 GitHub、自带远程大文件清单）
pmos init . --mode research-private --init-git --remote-url hpc:/srv/git/my-study.git
```

`pmos init` 全程**无损、不覆盖已有文件**（除非显式加 `--force`），并自动挂载 `git config core.hooksPath scripts/hooks`。

---

## 核心命令速查

| 命令 | 说明 |
| :--- | :--- |
| `pmos setup` | 自动检测并安装 Agent Skill 到 Claude / Codex / Gemini / `~/.agents/skills` |
| `pmos init [目录]` | 智能扫描仓库技术栈与目录，初始化 5 层记忆架构（支持 `--with claude,cursor,ci,all`） |
| `pmos bootstrap <owner/repo>` | 一键克隆 GitHub 仓库并自动完成全套项目记忆架构与桥接配置 |
| `pmos start [--offline]` | 开工体检：校验远端策略、工作区干净时安全 `ff-only` 拉取、打印 `CURRENT.md` + `TASKS.md`（若检测到 Beads 自动附加 `bd ready`） |
| `pmos handoff` | 收工交接：默认只读预览；`--commit -m "..." --files ...` 白名单提交；`--push` 独立推送 |
| `pmos doctor` | 9 项全量体检：控制面文件、Git Hooks、远端合规、`CURRENT.md` 行数、0 断链、超大文件、`.gitignore` 与开源生态检测 |
| `pmos adr "<决策标题>"` | 新建编号决策记录 `docs/decisions/ADR-XXXX-*.md` 并自动刷新 `INDEX.md` |
| `pmos archive <标签> <路径..>` | 将过时产物移入 Git 忽略的 `archive/pre_<标签>_YYYYMMDD/`、自动写溯源说明并校验 0 断链 |
| `pmos check` | 刷新 ADR 索引并扫描全库活跃 Markdown 确认 0 断链 |
| `pmos bare <主机:/路径.git>` | 在私有服务器生成（或 `--run` 执行）`chmod 700` 裸仓库与非破坏性 `post-receive` 自动快进钩子 |
| `pmos status` | 1 秒查看当前项目记忆策略与配置状态 |

---

## 内置两套安全预设

| 策略项 | `software-general`（通用软件/开源） | `research-private`（私有科研/实验室） |
| :--- | :---: | :---: |
| 公网 GitHub / GitLab 推送 | 允许 | **默认拦截**（仅放行显式白名单私有 SSH 远端） |
| 单文件体积上限 | `25 MB` | `10 MB` |
| `pre-commit` 私钥与 Token 扫描 | 开启 | 开启 |
| 拦截原始科研大矩阵（`.h5ad`/`.rds`/`.fastq.gz`/`.parquet` 等） | 可选 | **强制拦截** + 生成 `docs/manifests/REMOTE_DATA.tsv` |
| 屏蔽 AI 本地运行态与数据库（`.claude/`、`.gemini/`、`.codex/`、`*.sqlite`） | 强制 | 强制 |

---

## 开源生态联动

更多关于 **Beads (`bd`)**、**DVC**、**GitHub Spec Kit (`specify-cli`)**、**Graphify**、**Claude Code (`CLAUDE.md`)**、**Cursor (`.cursor/rules/`)** 与 **私有服务器 Bare Hub** 的组合用法，请查看 [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md)。

## 开源协议

[MIT](LICENSE) © 2026 IKK1998
