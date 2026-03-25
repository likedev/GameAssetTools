# -*- coding: utf-8 -*-
"""
GameAssetsTools to UE5.6 BarkSet DataAsset Import Script
========================================================

This script reads voice data from MySQL database and generates UE5.6 compatible
BarkSet DataAsset configuration files.

Usage:
    python import_to_ue.py --task weapon_shop_sample --output ./output
    python import_to_ue.py --task weapon_shop_sample --lang zh --output ./output
    python import_to_ue.py --all --output ./output
    python import_to_ue.py --scan --output ./output  # Scan and generate emotion mapping

Author: GameAssetsTools
Date: 2026-03-23
"""

import argparse
import csv
import json
import os
import shutil
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
from jinja2 import Environment, FileSystemLoader

# Database connection
import pymysql
from pymysql.cursors import DictCursor

# ============================================================
# Configuration
# ============================================================

# Database configuration (from backend/config_backend.py)
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "root",
    "database": "game_data",
    "charset": "utf8mb4",
}

# UE voice path configuration
UE_CONTENT_ROOT = r"D:/UE5/RichWorker 5.6/Content"
UE_VOICE_PATH = "/Voice"

# Audio base directory (from backend/routers/tts.py)
AUDIO_BASE = Path("F:/audio")

# Emotion to UE GameplayTag mapping (will be auto-generated or loaded from config)
DEFAULT_EMOTION_TAG_MAPPING = {
    "friendly": "Npc.Emotion.Friendly",
    "confident": "Npc.Emotion.Confident",
    "excited": "Npc.Emotion.Excited",
    "shocked": "Npc.Emotion.Shocked",
    "angry": "Npc.Emotion.Angry",
    "sad": "Npc.Emotion.Sad",
    "panicked": "Npc.Emotion.Panicked",
    "scared": "Npc.Emotion.Scared",
    "threatening": "Npc.Emotion.Threatening",
    "nervous": "Npc.Emotion.Nervous",
}

# Language to UE SubtitleTag mapping
LANG_TAG_MAPPING = {
    "en": "Bark.Language.English",
    "zh": "Bark.Language.Chinese",
}

# ============================================================
# Data Models
# ============================================================

@dataclass
class VoiceLine:
    """单条语音数据"""
    row_index: int
    en_text: str = ""
    zh_text: str = ""
    emotion: str = "friendly"
    temperature: str = "0.3"
    en_audio: str = ""
    zh_audio: str = ""
    en_status: str = "pending"
    zh_status: str = "pending"

    def to_ue_bark_entry(self, lang: str = "en") -> Dict[str, Any]:
        """转换为 UE5 BarkEntry 格式"""
        text = self.en_text if lang == "en" else self.zh_text
        audio_path = self.en_audio if lang == "en" else self.zh_audio

        # Build BarkID
        bark_id = f"{lang.upper()}_{self.row_index:04d}"

        # Parse emotions (support multi-emotion like "angry,0.8+nervous,0.3")
        emotions = self._parse_emotions()

        return {
            "BarkID": bark_id,
            "VoiceLines": [audio_path] if audio_path else [],
            "SubtitleTexts": [text] if text else [],
            "RequiredTags": [],
            "OptionalTags": [DEFAULT_EMOTION_TAG_MAPPING.get(em, "Bark.Emotion.Neutral") for em in emotions],
            "Weight": 1.0,
            "Probability": self._calculate_probability(),
            "Cooldown": 3.0,
            "VolumeMultiplier": 1.0,
            "PitchMultiplier": 1.0,
            "MinDistance": 0.0,
            "MaxDistance": 10000.0,
            "bCanPlayWhileMoving": True,
            "CustomBodyAnimation": "",
            "CustomFaceAnimation": "",
            "ChainBarks": [],
        }

    def _parse_emotions(self) -> List[str]:
        """解析情感标签（支持多情感）"""
        if not self.emotion:
            return ["friendly"]
        return [e.strip() for e in self.emotion.replace("+", ",").split(",") if e.strip()]

    def _calculate_probability(self) -> float:
        """根据温度计算触发概率（温度越高变化越大）"""
        try:
            temp = float(self.temperature)
            # 温度 0.3-1.0 -> 概率 1.0-0.8
            return max(0.8, 1.3 - temp)
        except (ValueError, TypeError):
            return 1.0


@dataclass
class TTSVoiceData:
    """TTS 语音数据集"""
    task_id: int
    name: str
    csv_path: str
    base_dir: str
    spk_prompt: str = ""
    voice_lines: List[VoiceLine] = field(default_factory=list)

    @classmethod
    def from_db(cls, task_name: str) -> Optional["TTSVoiceData"]:
        """从数据库加载任务数据"""
        conn = pymysql.connect(**DB_CONFIG, cursorclass=DictCursor)
        try:
            with conn.cursor() as cursor:
                # Get task info
                cursor.execute(
                    "SELECT * FROM tts_tasks WHERE name = %s LIMIT 1",
                    (task_name,)
                )
                task = cursor.fetchone()

                if not task:
                    print(f"Task '{task_name}' not found in database.")
                    return None

                # Get voice lines
                cursor.execute(
                    "SELECT * FROM tts_voice_lines WHERE task_id = %s ORDER BY row_index",
                    (task["id"],)
                )
                rows = cursor.fetchall()

                voice_lines = []
                for row in rows:
                    voice_lines.append(VoiceLine(
                        row_index=row["row_index"],
                        en_text=row.get("en_text", ""),
                        zh_text=row.get("zh_text", ""),
                        emotion=row.get("emotion", "friendly"),
                        temperature=row.get("temperature", "0.3"),
                        en_audio=row.get("en_audio", ""),
                        zh_audio=row.get("zh_audio", ""),
                        en_status=row.get("en_status", "pending"),
                        zh_status=row.get("zh_status", "pending"),
                    ))

                return cls(
                    task_id=task["id"],
                    name=task["name"],
                    csv_path=task["csv_path"],
                    base_dir=task["base_dir"],
                    spk_prompt=task.get("spk_prompt", ""),
                    voice_lines=voice_lines,
                )
        finally:
            conn.close()

    @classmethod
    def from_csv(cls, csv_path: str) -> Optional["TTSVoiceData"]:
        """从 CSV 文件加载数据"""
        csv_path = Path(csv_path)
        if not csv_path.exists():
            print(f"CSV file not found: {csv_path}")
            return None

        name = csv_path.stem
        base_dir = str(AUDIO_BASE / name)

        voice_lines = []
        with open(csv_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader):
                voice_lines.append(VoiceLine(
                    row_index=i,
                    en_text=row.get("en_text", ""),
                    zh_text=row.get("zh_text", ""),
                    emotion=row.get("emotion", "friendly"),
                    temperature=row.get("temperature", "0.3"),
                ))

        return cls(
            task_id=0,
            name=name,
            csv_path=str(csv_path),
            base_dir=base_dir,
            voice_lines=voice_lines,
        )


# ============================================================
# UE Export Functions
# ============================================================

@dataclass
class UEBarkSetExport:
    """UE5.6 BarkSet DataAsset 导出格式"""
    Metadata: Dict[str, Any] = field(default_factory=dict)
    DisplayName: str = ""
    Description: str = ""
    DefaultCooldown: float = 2.0
    BarkEntries: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "Metadata": self.Metadata,
            "DisplayName": self.DisplayName,
            "Description": self.Description,
            "DefaultCooldown": self.DefaultCooldown,
            "BarkEntries": self.BarkEntries,
        }


def generate_ue_bark_set(
    voice_data: TTSVoiceData,
    lang: str = "en",
    include_all_langs: bool = False,
) -> UEBarkSetExport:
    """
    生成 UE5.6 BarkSet DataAsset 配置

    Args:
        voice_data: TTS 语音数据
        lang: 主要语言 ("en" 或 "zh")
        include_all_langs: 是否包含所有语言版本

    Returns:
        UEBarkSetExport 对象
    """
    export = UEBarkSetExport()

    # Metadata
    export.Metadata = {
        "Source": "GameAssetsTools",
        "TaskName": voice_data.name,
        "TaskID": voice_data.task_id,
        "CSVPath": voice_data.csv_path,
        "BaseDir": voice_data.base_dir,
        "SpeakerPrompt": voice_data.spk_prompt,
        "GeneratedAt": datetime.now().isoformat(),
        "Language": lang,
        "TotalVoiceLines": len(voice_data.voice_lines),
        "GameAssetsToolsVersion": "1.0.0",
    }

    # Display info
    export.DisplayName = f"{voice_data.name.replace('_', ' ').title()} BarkSet"
    export.Description = f"Auto-generated BarkSet for {voice_data.name} from GameAssetsTools"

    # Generate bark entries
    if include_all_langs:
        # Generate entries for both languages
        for line in voice_data.voice_lines:
            export.BarkEntries.append(line.to_ue_bark_entry("en"))
            export.BarkEntries.append(line.to_ue_bark_entry("zh"))
    else:
        # Generate entries for selected language
        for line in voice_data.voice_lines:
            export.BarkEntries.append(line.to_ue_bark_entry(lang))

    return export


def generate_ue_audio_import_script(
    voice_data: TTSVoiceData,
    output_path: Path,
    asset_name: str = "BarkSet",
) -> Path:
    """
    生成 UE5 Python 脚本，用于导入音频文件到 UE

    Args:
        voice_data: TTS 语音数据
        output_path: BarkSet JSON 路径
        asset_name: 资产名称

    Returns:
        Python 脚本路径
    """
    # Build audio file list
    audio_files = []
    for line in voice_data.voice_lines:
        if line.en_audio:
            audio_files.append({
                "row_index": line.row_index,
                "lang": "en",
                "source_relative": line.en_audio,
                "source_absolute": str(AUDIO_BASE / voice_data.name / line.en_audio),
                "ue_path": f"{UE_VOICE_PATH}/{voice_data.name}/en/row_{line.row_index:04d}.WAV",
            })
        if line.zh_audio:
            audio_files.append({
                "row_index": line.row_index,
                "lang": "zh",
                "source_relative": line.zh_audio,
                "source_absolute": str(AUDIO_BASE / voice_data.name / line.zh_audio),
                "ue_path": f"{UE_VOICE_PATH}/{voice_data.name}/zh/row_{line.row_index:04d}.WAV",
            })

    script_content = f'''# -*- coding: utf-8 -*-
"""
UE5.6 Audio Import Script for {asset_name}
Generated by GameAssetsTools

Usage in UE Editor:
    import unreal
    unreal.EditorPythonScripting().exec_python_file("path/to/import_audio.py")

IMPORTANT: Before running this script:
1. Make sure audio files exist at the source paths below
2. The script will copy audio files to UE project directory

Source audio base: {AUDIO_BASE / voice_data.name}
Target UE path: {UE_VOICE_PATH}/{voice_data.name}
"""

import unreal
import os
import shutil
from pathlib import Path

# ============================================================
# Configuration
# ============================================================

PROJECT_CONTENT_PATH = "{UE_CONTENT_ROOT}"
TARGET_VOICE_PATH = "{UE_VOICE_PATH}/{voice_data.name}"
AUDIO_FILES = {json.dumps(audio_files, indent=4, ensure_ascii=False)}


def ensure_dir_exists(path: str) -> bool:
    """确保目录存在"""
    full_path = os.path.join(PROJECT_CONTENT_PATH, path.lstrip("/"))
    if not os.path.exists(full_path):
        try:
            os.makedirs(full_path, exist_ok=True)
            unreal.log(f"Created directory: {{full_path}}")
            return True
        except Exception as e:
            unreal.log_error(f"Failed to create directory {{full_path}}: {{e}}")
            return False
    return True


def copy_audio_to_project(source_path: str, dest_path: str) -> bool:
    """复制音频文件到 UE 项目目录"""
    if os.path.exists(dest_path):
        unreal.log(f"File already exists, skipping: {{dest_path}}")
        return True

    try:
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        shutil.copy2(source_path, dest_path)
        unreal.log(f"Copied: {{source_path}} -> {{dest_path}}")
        return True
    except Exception as e:
        unreal.log_error(f"Failed to copy {{source_path}}: {{e}}")
        return False


def import_audio_as_sound(asset_path: str) -> bool:
    """导入音频为 Sound 资产"""
    try:
        task = unreal.AssetImportTask()
        task.set_editor_property('filename', asset_path)
        task.set_editor_property('destination_path', str(Path(asset_path).parent))
        task.set_editor_property('replace_existing', True)
        task.set_editor_property('save', True)
        task.set_editor_property('automated', True)

        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

        if task.get_editor_property('imported_objects'):
            unreal.log(f"Imported: {{asset_path}}")
            return True
        else:
            unreal.log_warning(f"No objects imported for: {{asset_path}}")
            return False
    except Exception as e:
        unreal.log_error(f"Failed to import {{asset_path}}: {{e}}")
        return False


def main():
    """主函数"""
    unreal.log("=" * 60)
    unreal.log("Starting audio import for {asset_name}")
    unreal.log("=" * 60)

    success_count = 0
    fail_count = 0

    for audio_info in AUDIO_FILES:
        source_file = audio_info["source_absolute"]
        dest_file = os.path.join(
            PROJECT_CONTENT_PATH,
            TARGET_VOICE_PATH.lstrip("/"),
            audio_info["source_relative"].lstrip("/")
        )

        unreal.log(f"\\nProcessing: {{audio_info['source_relative']}}")

        # Check source file
        if not os.path.exists(source_file):
            unreal.log_error(f"Source file not found: {{source_file}}")
            fail_count += 1
            continue

        # Copy file
        if not copy_audio_to_project(source_file, dest_file):
            fail_count += 1
            continue

        # Import as Sound asset
        import_audio_as_sound(dest_file)
        success_count += 1

    unreal.log("=" * 60)
    unreal.log(f"Import complete!")
    unreal.log(f"Success: {{success_count}}, Failed: {{fail_count}}")
    unreal.log(f"Audio files copied to: {{PROJECT_CONTENT_PATH}}/{{TARGET_VOICE_PATH}}")
    unreal.log("=" * 60)


if __name__ == "__main__":
    main()
'''

    script_path = output_path.parent / f"{output_path.stem}_import_audio.py"
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(script_content)

    return script_path


def generate_ue_python_script(
    voice_data: TTSVoiceData,
    output_path: Path,
    asset_name: str = "BarkSet",
) -> Path:
    """
    生成 UE5 Python 脚本（用于在 UE 编辑器中创建 DataAsset）

    Args:
        voice_data: TTS 语音数据
        output_path: 输出目录
        asset_name: 资产名称

    Returns:
        Python 脚本路径
    """
    script_dir = Path(__file__).parent / "templates"
    env = Environment(loader=FileSystemLoader(str(script_dir), encoding="utf-8"))
    template = env.get_template("bark_set_asset_template.py.j2")

    voice_data_path = str((output_path.parent / (output_path.stem + "_voice_data.json")).resolve())

    script_content = template.render(
        asset_name=f"DA_{asset_name}",
        voice_data_name=voice_data.name,
        voice_data_path=voice_data_path,
    )

    script_path = output_path.parent / f"{output_path.stem}_create_asset.py"
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(script_content)

    return script_path


# ============================================================
# Emotion Tag Analysis
# ============================================================

@dataclass
class EmotionTagAnalysis:
    """情感标签分析结果"""
    tag_name: str
    count: int
    avg_temperature: float
    min_temperature: float
    max_temperature: float
    sample_texts_en: List[str] = field(default_factory=list)
    sample_texts_zh: List[str] = field(default_factory=list)


def analyze_emotion_tags(voice_data: TTSVoiceData) -> Dict[str, EmotionTagAnalysis]:
    """
    分析情感标签分布，生成统计信息

    Args:
        voice_data: TTS 语音数据

    Returns:
        情感标签分析结果字典
    """
    tag_stats: Dict[str, EmotionTagAnalysis] = {}

    for line in voice_data.voice_lines:
        emotions = line._parse_emotions()

        for emotion in emotions:
            if emotion not in tag_stats:
                tag_stats[emotion] = EmotionTagAnalysis(
                    tag_name=emotion,
                    count=0,
                    avg_temperature=0.0,
                    min_temperature=999.0,
                    max_temperature=0.0,
                )

            stats = tag_stats[emotion]
            stats.count += 1

            try:
                temp = float(line.temperature)
                stats.avg_temperature += temp
                stats.min_temperature = min(stats.min_temperature, temp)
                stats.max_temperature = max(stats.max_temperature, temp)
            except (ValueError, TypeError):
                pass

            # Collect samples
            if len(stats.sample_texts_en) < 3 and line.en_text:
                stats.sample_texts_en.append(line.en_text)
            if len(stats.sample_texts_zh) < 3 and line.zh_text:
                stats.sample_texts_zh.append(line.zh_text)

    # Calculate averages
    for emotion, stats in tag_stats.items():
        if stats.count > 0:
            stats.avg_temperature /= stats.count

    return tag_stats


def generate_emotion_mapping_config(
    voice_data: TTSVoiceData,
    output_path: Path,
) -> Path:
    """
    生成情感标签映射配置文件（用于通用性扩展）

    Args:
        voice_data: TTS 语音数据
        output_path: 输出文件路径

    Returns:
        配置文件路径
    """
    analysis = analyze_emotion_tags(voice_data)

    config = {
        "version": "1.0.0",
        "generated_at": datetime.now().isoformat(),
        "source_task": voice_data.name,
        "emotion_tags": {},
    }

    for emotion, stats in analysis.items():
        ue_tag = DEFAULT_EMOTION_TAG_MAPPING.get(emotion, f"Bark.Emotion.{emotion.title()}")

        config["emotion_tags"][emotion] = {
            "ue_gameplay_tag": ue_tag,
            "description": _get_emotion_description(emotion),
            "statistics": {
                "count": stats.count,
                "avg_temperature": round(stats.avg_temperature, 3),
                "min_temperature": stats.min_temperature if stats.min_temperature != 999.0 else 0.0,
                "max_temperature": stats.max_temperature,
            },
            "animation_hints": _get_emotion_animation_hints(emotion),
            "sample_texts": {
                "en": stats.sample_texts_en[:3],
                "zh": stats.sample_texts_zh[:3],
            }
        }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    return output_path


def _get_emotion_description(emotion: str) -> str:
    """获取情感描述"""
    descriptions = {
        "friendly": "友好、热情、乐于助人",
        "confident": "自信、确定、有把握",
        "excited": "兴奋、激动、热情高涨",
        "shocked": "震惊、惊讶、难以置信",
        "angry": "愤怒、生气、恼火",
        "sad": "悲伤、难过、沮丧",
        "panicked": "惊慌、恐慌、手足无措",
        "scared": "害怕、恐惧、担心",
        "threatening": "威胁、恐吓、有敌意",
        "nervous": "紧张、不安、焦虑",
    }
    return descriptions.get(emotion, "")


def _get_emotion_animation_hints(emotion: str) -> Dict[str, Any]:
    """获取情感动画提示"""
    hints = {
        "friendly": {
            "body_pose": "upright",
            "gesture": "open_hands",
            "facial": "smile",
            "intensity": "medium",
        },
        "confident": {
            "body_pose": "powerful",
            "gesture": "hands_on_hips",
            "facial": "stern",
            "intensity": "high",
        },
        "excited": {
            "body_pose": "energetic",
            "gesture": "pointing",
            "facial": "big_smile",
            "intensity": "high",
        },
        "shocked": {
            "body_pose": "stiff",
            "gesture": "hands_up",
            "facial": "wide_eyes",
            "intensity": "high",
        },
        "angry": {
            "body_pose": "aggressive",
            "gesture": "fist_pump",
            "facial": "frown",
            "intensity": "very_high",
        },
        "sad": {
            "body_pose": "slumped",
            "gesture": "wringing_hands",
            "facial": "frown",
            "intensity": "medium",
        },
        "panicked": {
            "body_pose": "erratic",
            "gesture": "frantic",
            "facial": "worried",
            "intensity": "very_high",
        },
        "scared": {
            "body_pose": "cowering",
            "gesture": "protecting_face",
            "facial": "wide_eyes",
            "intensity": "high",
        },
        "threatening": {
            "body_pose": "intimidating",
            "gesture": "pointing_accusatory",
            "facial": "stern",
            "intensity": "high",
        },
        "nervous": {
            "body_pose": "fidgety",
            "gesture": "rubbing_hands",
            "facial": "worried",
            "intensity": "medium",
        },
    }
    return hints.get(emotion, {})


# ============================================================
# Main Export Functions
# ============================================================

def export_to_ue(
    voice_data: TTSVoiceData,
    output_dir: Path,
    lang: str = "en",
    include_all_langs: bool = False,
    generate_ue_script: bool = True,
) -> Dict[str, Path]:
    """
    导出语音数据到 UE 配置

    Args:
        voice_data: TTS 语音数据
        output_dir: 输出目录
        lang: 主要语言
        include_all_langs: 是否包含所有语言
        generate_ue_script: 是否生成 UE Python 脚本

    Returns:
        输出文件路径字典
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # Generate asset name
    asset_name = f"{voice_data.name.title().replace('_', '')}BarkSet"

    outputs = {}

    # 1. Generate BarkSet JSON
    bark_set = generate_ue_bark_set(voice_data, lang, include_all_langs)
    bark_json_path = output_dir / f"{asset_name}.json"
    with open(bark_json_path, "w", encoding="utf-8") as f:
        json.dump(bark_set.to_dict(), f, ensure_ascii=False, indent=2)
    outputs["bark_set_json"] = bark_json_path

    # 2. Generate voice data JSON (raw data)
    voice_data_path = output_dir / f"{asset_name}_voice_data.json"
    voice_data_dict = {
        "metadata": bark_set.Metadata,
        "voice_lines": [
            {
                "row_index": vl.row_index,
                "en_text": vl.en_text,
                "zh_text": vl.zh_text,
                "emotion": vl.emotion,
                "temperature": vl.temperature,
                "en_audio": vl.en_audio,
                "zh_audio": vl.zh_audio,
                "en_status": vl.en_status,
                "zh_status": vl.zh_status,
            }
            for vl in voice_data.voice_lines
        ]
    }
    with open(voice_data_path, "w", encoding="utf-8") as f:
        json.dump(voice_data_dict, f, ensure_ascii=False, indent=2)
    outputs["voice_data_json"] = voice_data_path

    # 3. Generate emotion mapping config
    emotion_config_path = output_dir / f"{asset_name}_emotion_config.json"
    generate_emotion_mapping_config(voice_data, emotion_config_path)
    outputs["emotion_config"] = emotion_config_path

    # 4. Generate UE audio import script
    import_audio_script_path = generate_ue_audio_import_script(
        voice_data,
        bark_json_path,
        asset_name,
    )
    outputs["import_audio_script"] = import_audio_script_path

    # 5. Generate UE Python script
    if generate_ue_script:
        ue_script_path = generate_ue_python_script(
            voice_data,
            bark_json_path,
            asset_name,
        )
        outputs["ue_script"] = ue_script_path

    return outputs


def list_available_tasks() -> List[Dict[str, Any]]:
    """列出数据库中所有可用的 TTS 任务"""
    conn = pymysql.connect(**DB_CONFIG, cursorclass=DictCursor)
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT t.id, t.name, t.csv_path, t.base_dir,
                       COUNT(v.id) as voice_line_count,
                       SUM(CASE WHEN v.en_status = 'done' THEN 1 ELSE 0 END) as en_done_count,
                       SUM(CASE WHEN v.zh_status = 'done' THEN 1 ELSE 0 END) as zh_done_count
                FROM tts_tasks t
                LEFT JOIN tts_voice_lines v ON t.id = v.task_id
                GROUP BY t.id, t.name, t.csv_path, t.base_dir
                ORDER BY t.id DESC
            """)
            return cursor.fetchall()
    finally:
        conn.close()


# ============================================================
# CLI Entry Point
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="Import voice data from GameAssetsTools to UE5.6 BarkSet DataAsset",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Export specific task (Chinese)
  python import_to_ue.py --task weapon_shop_sample --lang zh --output ./output

  # Export with both languages
  python import_to_ue.py --task weapon_shop_sample --all-langs --output ./output

  # Export from CSV file directly
  python import_to_ue.py --csv ./my_voice_data.csv --output ./output

  # List available tasks
  python import_to_ue.py --list

  # Scan and analyze emotions
  python import_to_ue.py --task weapon_shop_sample --scan --output ./output

  # Export all tasks
  python import_to_ue.py --all --output ./output
        """
    )

    parser.add_argument("--task", type=str, help="Task name in database")
    parser.add_argument("--csv", type=str, help="CSV file path (alternative to --task)")
    parser.add_argument("--lang", type=str, default="en", choices=["en", "zh"],
                        help="Primary language (default: en)")
    parser.add_argument("--all-langs", action="store_true",
                        help="Include all language versions")
    parser.add_argument("--output", type=str, default="./ue_export",
                        help="Output directory (default: ./ue_export)")
    parser.add_argument("--list", action="store_true",
                        help="List available tasks from database")
    parser.add_argument("--scan", action="store_true",
                        help="Scan and generate emotion tag analysis")
    parser.add_argument("--all", action="store_true",
                        help="Export all tasks from database")

    args = parser.parse_args()

    # List mode
    if args.list:
        print("Available TTS Tasks in database:")
        print("-" * 80)
        tasks = list_available_tasks()
        for task in tasks:
            print(f"  [{task['id']}] {task['name']}")
            print(f"      Voice Lines: {task['voice_line_count']}")
            print(f"      EN Done: {task['en_done_count']}, ZH Done: {task['zh_done_count']}")
            print(f"      CSV: {task['csv_path']}")
            print()
        return 0

    # Load voice data
    voice_data = None

    if args.csv:
        voice_data = TTSVoiceData.from_csv(args.csv)
    elif args.task:
        voice_data = TTSVoiceData.from_db(args.task)
    elif args.all:
        tasks = list_available_tasks()
        if not tasks:
            print("No tasks found in database.")
            return 1

        output_dir = Path(args.output)
        for task in tasks:
            print(f"Exporting task: {task['name']}")
            vd = TTSVoiceData.from_db(task['name'])
            if vd:
                task_output_dir = output_dir / task['name']
                export_to_ue(vd, task_output_dir, args.lang, args.all_langs)
                print(f"  -> {task_output_dir}")
        print(f"\nAll tasks exported to: {output_dir}")
        return 0
    else:
        parser.print_help()
        return 1

    if not voice_data:
        print("Failed to load voice data.")
        return 1

    print(f"Loaded voice data: {voice_data.name}")
    print(f"  Total voice lines: {len(voice_data.voice_lines)}")
    print(f"  Base directory: {voice_data.base_dir}")

    # Scan mode
    if args.scan:
        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)

        analysis = analyze_emotion_tags(voice_data)
        print("\nEmotion Tag Analysis:")
        print("-" * 60)

        for emotion, stats in sorted(analysis.items(), key=lambda x: x[1].count, reverse=True):
            print(f"  {emotion}:")
            print(f"    Count: {stats.count}")
            print(f"    Avg Temperature: {stats.avg_temperature:.3f}")
            print(f"    Temperature Range: {stats.min_temperature:.1f} - {stats.max_temperature:.1f}")
            print(f"    UE Tag: {DEFAULT_EMOTION_TAG_MAPPING.get(emotion, 'Bark.Emotion.Neutral')}")
            print()

        # Generate emotion config
        config_path = generate_emotion_mapping_config(
            voice_data,
            output_dir / f"{voice_data.name}_emotion_config.json"
        )
        print(f"Emotion config saved to: {config_path}")
        return 0

    # Normal export
    output_dir = Path(args.output)
    outputs = export_to_ue(voice_data, output_dir, args.lang, args.all_langs)

    print(f"\nExport completed!")
    print(f"Output directory: {output_dir}")
    print("\nGenerated files:")
    for name, path in outputs.items():
        print(f"  [{name}] {path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
