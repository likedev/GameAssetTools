# GameAssetsTools

游戏资源管理工具集，包含前端界面和后端 API。

## 环境准备

### 前端依赖

```bash
cd fe
npm install
```

### 后端依赖

```bash
pip install -r requirements.txt
```

## 启动命令

### 后端
```bash
python -m uvicorn run_backend:app --reload --host 127.0.0.1 --port 8000
```

### 前端
```bash
cd fe && npm run dev
```
前端地址: http://localhost:5173

---

## 一键启动与开机自启

双击项目根目录下的 `start_game_assets_tools.cmd`，即可在后台启动 FastAPI 后端和 Vite 前端，并打开前端页面。

启动器会检查 `8000` 和 `5173` 端口，避免重复启动；运行日志写入 `logs/`。

为当前 Windows 用户安装开机自启快捷方式：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\install_startup.ps1
```

开机自启会静默拉起前后端，不会自动打开浏览器。

---

## TTS 语音生成模块

用于使用 IndexTTS2 为游戏 NPC 生成配音。

### CSV 格式

每行包含以下字段：

| 字段 | 说明 |
|---|---|
| `en_text` | 英文语音文字 |
| `zh_text` | 中文语音文字 |
| `emotion` | 情感向量（可选） |
| `temperature` | temperature 设置（可选） |

### 目录结构

- **声音文件基目录**: `F:/audio`
- **任务目录**: `F:/audio/{任务名}/{en,zh}/row_0001.wav`
- **IndexTTS2 路径**: `F:\ai\index-tts`

### 生成脚本

生成脚本必须在 **IndexTTS2 的 .venv 环境** 中运行：

```bash
cd F:\ai\index-tts

# 处理指定任务的 pending 数据
uv run python tools/tts_batch.py --task weapon_shop_sample

# 只生成英文
uv run python tools/tts_batch.py --task weapon_shop_sample --lang en

# 同时生成中英文
uv run python tools/tts_batch.py --task weapon_shop_sample --lang all

# 处理所有数据（包括已生成的）
uv run python tools/tts_batch.py --task weapon_shop_sample --mode all

# 指定音色参考音频
uv run python tools/tts_batch.py --task weapon_shop_sample --spk F:/Audio/AARefs/voice.wav

# 预览模式（不实际生成）
uv run python tools/tts_batch.py --task weapon_shop_sample --dry
```

> **注意**：必须先 `cd F:\ai\index-tts` 进入 IndexTTS2 目录，或将 `F:\ai\index-tts` 加入 `PYTHONPATH`，才能正确 import `indextts` 模块。

### 情感标签

CSV 中的 `emotion` 字段支持多情感混合，使用 `+` 分隔多个情感：

| 标签 | 情感 | 适用场景 |
|---|---|---|
| `friendly` | 友好/热情 | 欢迎顾客 |
| `confident` | 自信/沉稳 | 专业推销 |
| `excited` | 兴奋 | 大采购夸赞 |
| `shocked` | 震惊 | 被破坏时 |
| `angry` | 愤怒 | 臭骂玩家 |
| `sad` | 悲伤/低落 | 绝望求饶 |
| `panicked` | 恐慌 | 被威胁时 |
| `scared` | 恐惧 | 被枪指着 |
| `threatening` | 威胁/凶狠 | 反击威胁 |
| `nervous` | 紧张 | 谨慎应对 |

**多情感混合格式**：使用 `+` 分隔多个情感，可叠加不同强度

```
# 混合多个情感（等强度）
friendly+excited

# 混合多个情感并指定强度（情感名,强度）
friendly,0.8+excited,0.4

# 纯愤怒
angry

# 震惊+愤怒
shocked+angry

# 恐惧+紧张（害怕但强装镇定）
scared+nervous
```

**默认 temperature**：0.85（较高温度让语气更有活人感）

支持叠加强度：写 `angry,0.9` 表示在 angry 向量基础上乘以 0.9。

### 状态说明

| 状态 | 说明 | 颜色 |
|---|---|---|
| `pending` | 未生成 | 灰色 |
| `done` | 已生成 | 绿色 |
| `approved` | 满意 | 蓝色 |

### 数据库迁移

创建以下表（MySQL）：

```sql
CREATE TABLE tts_tasks (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(255) NOT NULL UNIQUE,
  csv_path TEXT NOT NULL,
  base_dir TEXT NOT NULL,
  spk_prompt TEXT,
  created_at DATETIME,
  updated_at DATETIME
);

CREATE TABLE tts_voice_lines (
  id INT AUTO_INCREMENT PRIMARY KEY,
  task_id INT NOT NULL,
  row_index INT NOT NULL,
  en_text TEXT,
  zh_text TEXT,
  emotion VARCHAR(255),
  temperature VARCHAR(50),
  en_audio TEXT,
  zh_audio TEXT,
  en_status VARCHAR(20) DEFAULT 'pending',
  zh_status VARCHAR(20) DEFAULT 'pending',
  created_at DATETIME,
  updated_at DATETIME,
  INDEX idx_task_id (task_id)
);
```

如果是已有数据库，执行以下 SQL 添加新字段：

```sql
ALTER TABLE tts_tasks ADD COLUMN spk_prompt TEXT AFTER base_dir;
```

---
