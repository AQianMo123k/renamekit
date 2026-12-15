# renamekit

[![CI](https://github.com/AQianMo123k/renamekit/actions/workflows/ci.yml/badge.svg)](https://github.com/AQianMo123k/renamekit/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/AQianMo123k/renamekit?display_name=tag)](https://github.com/AQianMo123k/renamekit/releases)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**安全、可脚本化的批量文件重命名工具**：默认只预览，自动检测冲突，一条命令撤销上一次重命名。

renamekit 是一个纯 Python 编写的命令行小工具（只使用标准库），并提供可选的 Tkinter 桌面窗口，专注解决日常批量改名的麻烦，同时尽量避免误改、覆盖数据。

## 特性

- **默认演练**：不加 `--apply` 不会改动任何文件。
- **多种变换**：字面替换、正则替换、前后缀、大小写、修改扩展名、编号序列。
- **筛选与排序**：通配符包含/排除、扩展名筛选、递归子目录；按文件名（自然排序）、修改时间或大小排序。
- **冲突检测**：拒绝覆盖已存在的文件，也拒绝多个文件映射到同一目标；`--on-conflict skip` 可跳过冲突文件。
- **两阶段执行**：支持 `a -> b`、`b -> a` 这类链式和互换改名，出错时尽力回滚。
- **撤销**：每次 `--apply` 都会写入 `.renamekit-undo.json`，用 `renamekit undo` 一键还原。
- **可选桌面界面**：`renamekit gui` 提供相同的预览、冲突高亮、执行和撤销流程。
- **安全默认**：递归时跳过符号链接、`.git`、`.svn`、`node_modules` 和虚拟环境；撤销记录本身不会被当作待改名的文件。
- **零运行时依赖**：命令行版本只用标准库，支持 Windows、macOS、Linux 和 Python 3.9+；桌面界面额外使用标准库 Tkinter。

## 安装

项目暂未发布到 PyPI，从源码安装：

```bash
git clone https://github.com/AQianMo123k/renamekit.git
cd renamekit
python -m pip install .
```

版本说明见 [CHANGELOG.md](CHANGELOG.md) 和
[Releases 页面](https://github.com/AQianMo123k/renamekit/releases)。

或者用 [pipx](https://pipx.pypa.io/) 安装到独立环境：

```bash
pipx install .
```

桌面界面需要 Tkinter。官方 Windows、macOS Python 安装包通常自带；部分
Linux 发行版需要单独安装（例如 `sudo apt install python3-tk`）。可以用
`python -m tkinter` 检查是否可用。

## 快速开始

```bash
# 1. 预览：把 JPEG 文件名里的 IMG_ 换成 holiday_
renamekit "C:\photos" --ext .jpg --replace IMG_ holiday_

# 2. 确认无误后执行
renamekit "C:\photos" --ext .jpg --replace IMG_ holiday_ --apply

# 3. 想反悔：先预览撤销，再恢复
renamekit undo "C:\photos"
renamekit undo "C:\photos" --apply
```

也可以打开桌面窗口完成同样的流程：

```bash
renamekit gui "C:\photos"
```

## 用法

```text
renamekit [DIRECTORY] [options]
renamekit undo [DIRECTORY] [--apply]
renamekit gui [DIRECTORY]
```

`DIRECTORY` 默认是当前目录。变换按固定顺序执行：

1. `--replace OLD NEW`
2. `--regex PATTERN REPLACEMENT`
3. `--prefix TEXT`、`--suffix TEXT`
4. `--case lower|upper|title`
5. `--sequence TEMPLATE`
6. `--new-ext EXT`

除 `--new-ext` 外，所有变换都作用于文件名主体（stem），也就是去掉最后一个扩展名的部分。

常用选项：

| 选项 | 说明 |
| --- | --- |
| `-r`, `--recursive` | 递归子目录（自动跳过 `.git` 等目录） |
| `--include GLOB` | 只处理匹配通配符的文件，可重复 |
| `--exclude GLOB` | 跳过匹配通配符的文件，可重复 |
| `--ext EXT[,EXT...]` | 只处理指定扩展名 |
| `--replace OLD NEW` | 字面替换，可重复 |
| `--regex PATTERN REPLACEMENT` | 正则替换，可重复 |
| `--prefix TEXT` / `--suffix TEXT` | 添加前缀/后缀 |
| `--case lower\|upper\|title` | 改变大小写 |
| `--new-ext EXT` | 替换扩展名 |
| `--sequence TEMPLATE` | 按模板编号，如 `photo_{n:03d}` |
| `--start N` / `--step N` | 编号起点/步长（默认 1/1） |
| `--sort name\|mtime\|size` | 编号排序方式，默认自然排序 |
| `--apply` | 真正执行，不加则只预览 |
| `--on-conflict error\|skip` | 冲突时报错（默认）或跳过 |

更多示例和英文完整说明见 [README.md](README.md)。

详细使用说明（含筛选细节和常见问题）见
[docs/USAGE.zh-CN.md](docs/USAGE.zh-CN.md)（[English](docs/USAGE.md)）。

## 桌面界面

![renamekit 桌面界面](docs/screenshot.png)

```bash
renamekit gui
renamekit gui "C:\photos"
```

在窗口中填写与命令行相同的改名规则，可选筛选和排序，然后点击
**Preview**。在确认 **Apply** 之前不会改动任何文件。冲突行会高亮，且
**Apply** 保持禁用；预览后修改规则或筛选条件会清空表格，需要重新预览。
**Undo last** 可恢复该目录最近一次执行。

预览、执行和撤销调用与命令行相同的核心函数，包含冲突检查与两阶段移动。
详见 [docs/USAGE.zh-CN.md](docs/USAGE.zh-CN.md#桌面界面)。

## 安全说明

- 默认只预览，加 `--apply` 才会改名；
- 目标已存在或有重复目标时直接中止，不会静默覆盖；
- 先改成临时名再改成目标名，支持链式和互换改名；
- 每次执行写入撤销记录，只保留最近一次；
- 撤销记录中的路径会做越界校验。

## 限制

- 只重命名普通文件，不处理目录。
- 每个目录只有一个撤销槽位，没有重做。
- 桌面界面为可选组件，需要 Tkinter 和图形显示；暂时没有保存预设和多次撤销历史。
- 桌面界面同步扫描目录：目录非常大时窗口会短暂无响应。

## 开发

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

欢迎贡献代码，详见 [CONTRIBUTING.md](CONTRIBUTING.md)。
实现细节见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 许可

[MIT](LICENSE)
