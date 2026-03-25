# Bark 导入脚本使用说明

## 脚本位置

```
D:\code\py\GameAssetsTools\scripts\
├── generate_gunstoreboss_bark.py  # GunStoreBoss 专用
└── import_to_ue.py                 # 通用导入
```

## 环境依赖

```bash
pip install pymysql
```

## generate_gunstoreboss_bark.py

从 CSV 或数据库生成 GunStoreBoss 的 BarkSet 配置。

```bash
# 使用示例 CSV
python generate_gunstoreboss_bark.py --sample-csv

# 指定输出目录
python generate_gunstoreboss_bark.py --sample-csv --output ./ue_export
```

## import_to_ue.py

通用导入脚本，支持数据库和 CSV。

```bash
# 列出数据库中的任务
python import_to_ue.py --list

# 从数据库导出
python import_to_ue.py --task weapon_shop_sample --output ./output

# 从 CSV 导入
python import_to_ue.py --csv ./my_data.csv --output ./output

# 分析情感标签分布
python import_to_ue.py --task weapon_shop_sample --scan --output ./output

# 导出所有任务
python import_to_ue.py --all --output ./output
```

## 输出文件

运行后会生成以下文件：

| 文件 | 说明 |
|------|------|
| `{AssetName}.json` | BarkSet 主配置 |
| `{AssetName}_voice_data.json` | 原始语音数据 |
| `{AssetName}_emotion_config.json` | 情感标签映射 |
| `{AssetName}_import_audio.py` | UE 音频导入脚本 |
| `{AssetName}_create_asset.py` | UE DataAsset 创建脚本 |

## UE 导入步骤

1. 运行 Python 脚本导出配置
2. 运行 `*_import_audio.py` 复制音频到 UE 项目
3. 在 UE Editor 中导入 WAV 文件（路径：`/Voice/{task}/en`）
4. 运行 `*_create_asset.py` 创建 DataAsset
