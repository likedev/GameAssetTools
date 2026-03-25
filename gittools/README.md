# gittools

Git 辅助工具集，提供文件过滤扫描与 git 操作功能。

## ggls — Git Global List & Stage

递归扫描目录，按文件名模式和文件大小筛选文件，并支持直接 git add。

### 安装

```bash
# 方式 1：直接运行（项目根目录执行）
python -m gittools.ggls <args>

# 方式 2：通过批处理脚本（需确保 python 在 PATH 中）
ggls.bat <args>
```

> 将 `gittools` 目录加入 `PYTHONPATH`，或从项目根目录运行即可。

### 用法

```
ggls <root_dir> [options]
```

| 参数 | 说明 |
|------|------|
| `root_dir` | 要扫描的根目录（相对或绝对路径），默认为当前目录 `.` |

### 选项

| 选项 | 说明 |
|------|------|
| `--include PATTERNS` | 逗号分隔的 glob 模式，仅包含匹配的文件（如 `DA_*,BP_*`），默认包含所有 |
| `--exclude PATTERNS` | 逗号分隔的 glob 模式，排除匹配的文件（如 `T_*,M_*`） |
| `--size CONDITION` | 按大小过滤：` <N[KB\|MB\|GB]` 小于、`>N[KB\|MB\|GB]` 大于、`=N[KB\|MB\|GB]` 等于 |
| `--action ACTION` | 对匹配文件执行的操作：`list`（默认）打印路径、`gitadd` 执行 git add、`count` 仅计数 |
| `--dry-run` | 预览模式，仅显示将要执行 git add 的文件，不做实际更改 |
| `--no-recursive` | 禁用递归扫描，仅扫描根目录的直接子项 |
| `--verbose`, `-v` | 打印详细统计信息（被排除的文件数量等） |

### 大小条件格式

```
<100KB   小于 100KB
>2MB     大于 2MB
=1GB     等于 1GB
<=500KB  小于等于 500KB（可选）
>=10MB   大于等于 10MB（可选）
```

支持单位：`B`、`KB`、`MB`、`GB`。

### 示例

```bash
# 仅列出 voice/data 目录下以 DA_, BP_, ST_, STT_, AIC_, E_ 开头的文件
ggls ./voice/data --include DA_*,BP_*,ST_*,STT_*,AIC_*,E_*

# 对匹配的文件执行 git add
ggls ./voice/data --include DA_*,BP_*,ST_*,STT_*,AIC_*,E_* --action gitadd

# 列出所有 WAV 文件且小于 100KB
ggls ./voice/data --include *.wav --size <100KB

# 排除 uasset 文件，列出大于 5MB 的文件（预览模式）
ggls ./voice/data --exclude *.uasset --size >5MB --action gitadd --dry-run

# 统计匹配文件数量
ggls ./voice/data --include DA_*,BP_* --action count

# 详细模式：显示排除原因和统计摘要
ggls ./voice/data --include DA_*,BP_* -v
```

### 工作流程

```bash
# 1. 先预览会添加哪些文件
ggls ./Data --include *.uasset --action gitadd --dry-run

# 2. 确认无误后实际执行
ggls ./Data --include *.uasset --action gitadd
```
