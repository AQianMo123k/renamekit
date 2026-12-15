# renamekit 使用说明

renamekit 提供两种入口，共用同一套核心逻辑：

- `renamekit`：命令行界面（默认只预览）
- `renamekit gui [DIRECTORY]`：可选的 Tkinter 桌面窗口

两种入口都会先预览、检测冲突，并在目标目录维护同一个“最近一次撤销”记录。

## 命令速查

```text
renamekit [DIRECTORY] [options]
renamekit undo [DIRECTORY] [--apply]
renamekit gui [DIRECTORY]
```

`DIRECTORY` 默认是当前目录。命令行退出码：成功为 `0`，改名或运行错误为
`1`，参数错误为 `2`。

## 预览、执行、撤销

```bash
# 只预览，不改动磁盘
renamekit "$HOME/photos" --ext .jpg --replace IMG_ holiday_

# 确认后执行同一计划
renamekit "$HOME/photos" --ext .jpg --replace IMG_ holiday_ --apply

# 先预览撤销，再恢复
renamekit undo "$HOME/photos"
renamekit undo "$HOME/photos" --apply
```

一次成功的 `--apply` 会在本次重命名的顶层目录写入 `.renamekit-undo.json`。
该目录下一次执行 `--apply` 时会替换旧记录。撤销会恢复最近一次记录，然后
删除该记录。

## 文件名如何生成

所有变换按固定顺序执行。替换、正则、前后缀和大小写作用于文件名的**主体**
（stem，即去掉最后一个扩展名后的部分）；随后 `--new-ext` 才替换扩展名。

1. `--replace OLD NEW`：字面文本替换，可重复
2. `--regex PATTERN REPLACEMENT`：用 Python `re.sub` 对主体做正则替换，可重复
3. `--prefix TEXT`，然后 `--suffix TEXT`：给主体加前缀/后缀
4. `--case lower|upper|title`：转换大小写
5. `--sequence TEMPLATE`：用包含 `{n}` 的模板重写主体，例如 `photo_{n:03d}`
6. `--new-ext EXT`：替换扩展名（开头的点可省略）

最终文件名没有变化的文件会被跳过。

示例：

```bash
# 正则反向引用使用 Python re 语法
renamekit ./screenshots --regex "^Screenshot_(.+)" "shot_\1"

# 按修改时间编号，从 100 开始、步长 10
renamekit ./photos --ext .jpg --sort mtime \
  --sequence "vacation_{n:03d}" --start 100 --step 10

# 递归把所有 Markdown 文件名转成小写
renamekit ./notes -r --ext .md --case lower

# 对匹配的文件替换扩展名
renamekit ./raw --include "*.png" --new-ext .jpg --apply
```

## 选择文件

| 选项 | 说明 |
| --- | --- |
| `-r`, `--recursive` | 包含子目录中的文件 |
| `--include GLOB` | 只保留匹配该通配符的文件名；可重复 |
| `--exclude GLOB` | 跳过匹配该通配符的文件名；可重复 |
| `--ext EXT[,EXT...]` | 只保留这些扩展名；不区分大小写，点可省略 |
| `--sort name\|mtime\|size` | `--sequence` 的排序方式；`name` 为自然排序 |

通配符匹配的是文件名（`Path.name`），不是完整路径。`--include`、`--exclude`
可以组合使用，且都先于 `--ext` 生效。

递归模式会跳过 `.git`、`.hg`、`.svn`、`.venv`、`venv`、`node_modules` 和
`__pycache__`。符号链接（文件和目录）永远不会被选中或改名。除此之外隐藏
文件按普通文件处理，但撤销记录 `.renamekit-undo.json` 始终会被忽略。

## 冲突与执行安全

真正移动文件之前，renamekit 会检查整个计划：

- 目标已存在，且该目标不在本次计划的源文件中：冲突；
- 两个不同源文件映射到同一个目标：冲突；
- `a -> b`、`b -> a` 这类互换或链式改名是允许的，因为源文件也在计划中。

默认遇到冲突会中止，且不改变任何文件。`--on-conflict skip` 会保留不冲突的
操作，在 stderr 中报告冲突项并跳过它们。执行采用两阶段方式：先把所有源文件
移动到同目录下的唯一临时名，再从临时名移动到目标名。如果某一步失败，
renamekit 会尽力回滚已经完成的移动。

所有移动成功后才写入撤销记录。如果写入撤销记录失败，renamekit 会明确提示
文件已改名，但当前无法撤销。

## 桌面界面

```bash
renamekit gui                 # 当前目录
renamekit gui "C:\photos"     # 指定目录
```

也可以直接运行 `python -m renamekit.gui`。

窗口提供与命令行相同的规则：

1. 选择目录，填写任意改名规则（替换、正则、前后缀、大小写、新扩展名，或
   带起点/步长的编号模板）。
2. 可选地按扩展名、包含/排除通配符筛选，并设置排序、递归和“移除扩展名”。
3. 点击 **Preview**。此时不会改任何文件；表格列出当前名和新名，冲突行会
   高亮，**Apply** 保持禁用。
4. 检查计划后点击 **Apply**，真正移动前会弹出确认框。
5. 点击 **Undo last** 恢复该目录最近一次执行。

预览后修改任何规则或筛选条件都会清空表格并禁用 **Apply**，需要重新预览。
预览、执行和撤销与命令行调用相同的核心函数，包含冲突检查与两阶段移动。

官方 Windows、macOS Python 安装包自带 Tkinter。部分 Linux 发行版需要单独
安装 Tk 包，例如 `sudo apt install python3-tk`。如果 Tkinter 或图形显示
不可用，GUI 测试会自动跳过；命令行版本没有运行时依赖，并且只有在使用
`renamekit gui` 时才会导入 Tkinter。

### 桌面界面限制

- 暂时没有保存预设和多次撤销历史。
- 与命令行一样，只重命名普通文件。
- 大目录会同步读取并一次性生成预览；表格可以滚动，但没有分页或虚拟化。

## 常见问题

- **`error: no rename rule given`**：至少传入 `--replace`、`--regex`、
  `--prefix`、`--suffix`、`--case`、`--new-ext`、`--sequence` 之一。
- **`sequence template must contain a {n} placeholder`**：`--sequence`
  模板必须包含 `{n}`，例如 `file_{n:02d}`。
- **`target already exists`**：排除冲突源文件、调整规则，或使用
  `--on-conflict skip`。
- **`no undo record found`**：撤销只覆盖该顶层目录最近一次成功执行。切换
  目录或再次执行都会改变可撤销的记录。
- **`the desktop interface needs Tkinter`**：为当前 Python 安装 Tk 包
  （Windows/macOS 安装包通常自带；Linux 可尝试 `python3-tk`）。
