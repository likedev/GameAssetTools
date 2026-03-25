# -*- coding: utf-8 -*-
"""
Quick Generator for GunStoreBoss BarkSet
========================================

专门用于生成武器店老板 (GunStoreBoss) 的 UE5.6 BarkSet DataAsset。

Usage:
    python generate_gunstoreboss_bark.py --sample-csv

Author: GameAssetsTools
Date: 2026-03-23
"""

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Dict, Any, List, Optional

# Try to import pymysql, show helpful message if not available
try:
    import pymysql
    from pymysql.cursors import DictCursor
    HAS_PYMysql = True
except ImportError:
    HAS_PYMysql = False

# ============================================================
# Configuration
# ============================================================

# GunStoreBoss specific task name in database
GUNSTORE_TASK_NAME = "weapon_shop_sample"

# Alternative: Use sample CSV file directly
SAMPLE_CSV_PATH = Path(__file__).parent / "weapon_shop_sample.csv"

# Output directory
OUTPUT_DIR = Path(__file__).parent.parent.parent / "ue_export" / "gunstoreboss"

# UE asset paths
UE_CONTENT_ROOT = r"D:\UE5\RichWorker 5.6\Content"  # UE 项目 Content 目录
UE_VOICE_PATH = "/Voice/GunStoreBoss"  # UE 内的语音导入路径

# Audio source directory
AUDIO_SOURCE_BASE = Path("F:/audio")  # 源音频文件目录

# Database configuration
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "root",
    "database": "game_data",
    "charset": "utf8mb4",
}

# Emotion to UE GameplayTag mapping (Npc. prefix)
EMOTION_TAG_MAPPING = {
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
    "neutral": "Npc.Emotion.Neutral",
}


# ============================================================
# Character Configuration
# ============================================================

GUNSTORE_CHARACTER_CONFIG = {
    "character_name": "GunStoreBoss",
    "display_name": "Weapon Shop Keeper",
    "description": "A friendly but wary weapon shop owner in a cyberpunk city",
    "voice_characteristics": {
        "pitch_shift": 1.0,
        "vocal_weight": 0.6,
        "personality": "friendly but cautious, confident in merchandise",
    },
    "ue_voice_path": UE_VOICE_PATH,
}


# ============================================================
# Data Loading
# ============================================================

def load_from_csv(csv_path: Path) -> List[Dict[str, Any]]:
    """从 CSV 文件加载语音数据"""
    import csv

    if not csv_path.exists():
        print(f"Error: CSV file not found: {csv_path}")
        return []

    rows = []
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            rows.append({
                "row_index": i,
                "en_text": row.get("en_text", ""),
                "zh_text": row.get("zh_text", ""),
                "emotion": row.get("emotion", "friendly"),
                "temperature": row.get("temperature", "0.3"),
                "en_audio": "",
                "zh_audio": "",
                "en_status": "pending",
                "zh_status": "pending",
            })
    return rows


def load_from_database(task_name: str) -> Optional[Dict[str, Any]]:
    """从数据库加载任务数据"""
    if not HAS_PYMysql:
        return None

    try:
        conn = pymysql.connect(**DB_CONFIG, cursorclass=DictCursor)
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM tts_tasks WHERE name = %s LIMIT 1",
                (task_name,)
            )
            task = cursor.fetchone()

            if not task:
                print(f"Task '{task_name}' not found in database.")
                return None

            cursor.execute(
                "SELECT * FROM tts_voice_lines WHERE task_id = %s ORDER BY row_index",
                (task["id"],)
            )
            rows = cursor.fetchall()

            voice_lines = []
            for row in rows:
                voice_lines.append({
                    "row_index": row["row_index"],
                    "en_text": row.get("en_text", ""),
                    "zh_text": row.get("zh_text", ""),
                    "emotion": row.get("emotion", "friendly"),
                    "temperature": row.get("temperature", "0.3"),
                    "en_audio": row.get("en_audio", ""),
                    "zh_audio": row.get("zh_audio", ""),
                    "en_status": row.get("en_status", "pending"),
                    "zh_status": row.get("zh_status", "pending"),
                })

            return {
                "task": task,
                "voice_lines": voice_lines,
            }
    except Exception as e:
        print(f"Database error: {e}")
        return None


# ============================================================
# Bark Entry Generation
# ============================================================

def parse_emotions(emotion_str: str) -> List[str]:
    """解析情感标签"""
    if not emotion_str:
        return ["friendly"]
    return [e.strip() for e in emotion_str.replace("+", ",").split(",") if e.strip()]


def generate_bark_entry(
    row: Dict[str, Any],
    lang: str = "en",
) -> Dict[str, Any]:
    """生成单个 Bark Entry (英文版)"""
    text = row["en_text"]
    audio_path = row["en_audio"]

    bark_id = f"EN_{row['row_index']:04d}"

    emotions = parse_emotions(row["emotion"])
    context_tags = assign_context_tags(row)

    try:
        temp = float(row.get("temperature", "0.3"))
        probability = max(0.8, 1.3 - temp)
    except (ValueError, TypeError):
        probability = 1.0

    entry = {
        "BarkID": bark_id,
        "SubtitleTexts": [text] if text else [],
        "RequiredTags": context_tags,
        "OptionalTags": [EMOTION_TAG_MAPPING.get(em, "Npc.Emotion.Neutral") for em in emotions],
        "Weight": 1.0,
        "Probability": probability,
        "Cooldown": 3.0,
        "VolumeMultiplier": 1.0,
        "PitchMultiplier": 1.0,
        "MinDistance": 0.0,
        "MaxDistance": 10000.0,
        "bCanPlayWhileMoving": True,
        "Priority": 0,
        "CustomBodyAnimation": "",
        "CustomFaceAnimation": "",
        "ChainBarks": [],
    }

    # Generate UE audio path
    if audio_path:
        # audio_path 格式: "en/row_0001.wav"
        # 转换为 UE 路径: "/Game/Voice/GunStoreBoss/en/row_0001"
        audio_name = Path(audio_path).stem  # 去掉扩展名
        entry["VoiceLines"] = [f"{UE_VOICE_PATH}/en/{audio_name}.WAV"]
    else:
        entry["VoiceLines"] = []

    return entry


def assign_context_tags(row: Dict[str, Any]) -> List[str]:
    """
    根据文本内容智能分配上下文标签 (Npc. prefix)
    """
    tags = []
    en_text = row.get("en_text", "").lower()
    zh_text = row.get("zh_text", "").lower()

    # Greeting patterns
    greeting_patterns = ["welcome", "hey", "hello", "hi", "光临", "你好"]
    if any(p in en_text for p in greeting_patterns):
        tags.append("Npc.Context.Greeting")

    # Purchase patterns
    purchase_patterns = ["buy", "purchase", "checkout", "pay", "price", "价格", "买", "购买"]
    if any(p in en_text for p in purchase_patterns):
        tags.append("Npc.Context.Purchase")

    # Threat patterns
    threat_patterns = ["stop", "don't", "警察", "报警", "police", "break"]
    if any(p in en_text for p in threat_patterns) and any(p in en_text for p in ["!"]):
        tags.append("Npc.Context.Threatened")

    # Attack patterns
    attack_patterns = ["destroy", "break", "shoot", "kill", "砸", "杀", "开枪"]
    if any(p in en_text for p in attack_patterns):
        tags.append("Npc.Context.UnderAttack")

    # Scared patterns
    scared_patterns = ["scared", "please", "don't hurt", "求", "别", "害怕"]
    if any(p in en_text for p in scared_patterns):
        tags.append("Npc.Context.Scared")

    # Large purchase patterns
    if "whole" in en_text or "entire" in en_text or "army" in en_text or "全部" in zh_text:
        tags.append("Npc.Context.LargePurchase")

    return tags


# ============================================================
# BarkSet Generation
# ============================================================

def generate_bark_set(
    voice_lines: List[Dict[str, Any]],
    character_config: Dict[str, Any],
) -> Dict[str, Any]:
    """生成完整的 BarkSet 数据 (英文版)"""

    bark_entries = []

    for row in voice_lines:
        bark_entries.append(generate_bark_entry(row, "en"))

    return {
        "Metadata": {
            "Source": "GameAssetsTools",
            "CharacterName": character_config["character_name"],
            "DisplayName": character_config["display_name"],
            "Description": character_config["description"],
            "GeneratedAt": "2026-03-23T00:00:00",
            "Language": "en",
            "TotalBarkEntries": len(bark_entries),
            "TotalSourceLines": len(voice_lines),
            "Version": "1.0.0",
            "UEVoicePath": character_config["ue_voice_path"],
        },
        "DisplayName": character_config["display_name"],
        "Description": character_config["description"],
        "DefaultCooldown": 2.0,
        "BarkEntries": bark_entries,
    }


# ============================================================
# Emotion Config Generation
# ============================================================

def generate_emotion_config(voice_lines: List[Dict[str, Any]]) -> Dict[str, Any]:
    """生成情感标签配置文件"""

    emotion_stats: Dict[str, Dict[str, Any]] = {}

    emotion_descriptions = {
        "friendly": "Friendly, enthusiastic, helpful - Used for daily conversations and greetings",
        "confident": "Confident, assured - Used when showing merchandise or negotiating",
        "excited": "Excited, enthusiastic - Used for large purchases or special deals",
        "shocked": "Shocked, surprised - Used for unexpected events",
        "angry": "Angry, upset - Used when threatened or attacked",
        "sad": "Sad, upset - Used after losses or being hurt",
        "panicked": "Panicked, frantic - Used in dangerous or emergency situations",
        "scared": "Scared, fearful - Used when life is threatened",
        "threatening": "Threatening, intimidating - Used when counter-threating",
        "nervous": "Nervous, anxious - Used in stressful situations",
    }

    animation_hints = {
        "friendly": {
            "body_animation": "idle_talking_friendly",
            "face_animation": "smile",
            "intensity": "medium",
        },
        "confident": {
            "body_animation": "idle_talking_confident",
            "face_animation": "stern_smile",
            "intensity": "medium",
        },
        "excited": {
            "body_animation": "idle_talking_excited",
            "face_animation": "big_smile",
            "intensity": "high",
        },
        "shocked": {
            "body_animation": "react_shocked",
            "face_animation": "wide_eyes",
            "intensity": "high",
        },
        "angry": {
            "body_animation": "idle_talking_aggressive",
            "face_animation": "frown_angry",
            "intensity": "very_high",
        },
        "sad": {
            "body_animation": "idle_talking_sad",
            "face_animation": "frown_sad",
            "intensity": "medium",
        },
        "panicked": {
            "body_animation": "idle_talking_panicked",
            "face_animation": "worried",
            "intensity": "very_high",
        },
        "scared": {
            "body_animation": "cower_talking",
            "face_animation": "wide_eyes_scared",
            "intensity": "high",
        },
        "threatening": {
            "body_animation": "idle_talking_threatening",
            "face_animation": "stern_threat",
            "intensity": "high",
        },
        "nervous": {
            "body_animation": "idle_talking_nervous",
            "face_animation": "worried",
            "intensity": "medium",
        },
    }

    # Count emotions
    for row in voice_lines:
        emotions = parse_emotions(row["emotion"])
        for emotion in emotions:
            if emotion not in emotion_stats:
                emotion_stats[emotion] = {
                    "count": 0,
                    "temperatures": [],
                    "samples_en": [],
                }
            emotion_stats[emotion]["count"] += 1
            try:
                emotion_stats[emotion]["temperatures"].append(float(row["temperature"]))
            except (ValueError, TypeError):
                pass
            if len(emotion_stats[emotion]["samples_en"]) < 2:
                if row["en_text"]:
                    emotion_stats[emotion]["samples_en"].append(row["en_text"])

    # Build config
    emotion_tags = {}
    for emotion, stats in emotion_stats.items():
        temps = stats["temperatures"]
        avg_temp = sum(temps) / len(temps) if temps else 0.3

        emotion_tags[emotion] = {
            "ue_gameplay_tag": EMOTION_TAG_MAPPING.get(emotion, f"Npc.Emotion.{emotion.title()}"),
            "description": emotion_descriptions.get(emotion, ""),
            "statistics": {
                "count": stats["count"],
                "avg_temperature": round(avg_temp, 3),
                "min_temperature": min(temps) if temps else 0.3,
                "max_temperature": max(temps) if temps else 0.3,
            },
            "animation_hints": animation_hints.get(emotion, {
                "body_animation": "idle_talking",
                "face_animation": "neutral",
                "intensity": "medium",
            }),
            "sample_texts": {
                "en": stats["samples_en"],
            },
        }

    return {
        "version": "1.0.0",
        "generated_at": "2026-03-23T00:00:00",
        "source_task": GUNSTORE_TASK_NAME,
        "emotion_tags": emotion_tags,
    }


# ============================================================
# Audio Import Script Generator
# ============================================================

def generate_ue_audio_import_script(
    voice_lines: List[Dict[str, Any]],
    task_name: str,
    output_path: Path,
) -> None:
    """
    生成 UE5 Python 脚本，用于导入音频文件到 UE
    """

    # Build audio file list
    audio_files = []
    for row in voice_lines:
        if row.get("en_audio"):
            # en_audio 格式: "en/row_0001.wav"
            audio_files.append({
                "row_index": row["row_index"],
                "source_relative": row["en_audio"],  # e.g., "en/row_0001.wav"
                "source_absolute": str(AUDIO_SOURCE_BASE / task_name / row["en_audio"]),
                "ue_path": f"{UE_VOICE_PATH}/en/row_{row['row_index']:04d}.WAV",
            })

    script_content = f'''# -*- coding: utf-8 -*-
"""
UE5.6 Audio Import Script for {task_name}
Generated by GameAssetsTools

Usage in UE Editor:
    import unreal
    unreal.EditorPythonScripting().exec_python_file("path/to/import_audio.py")

IMPORTANT: Before running this script:
1. Make sure audio files exist at the source paths below
2. The script will copy audio files to UE project directory
3. Then import them as Sound assets

Source audio base: {AUDIO_SOURCE_BASE / task_name}
Target UE path: {UE_VOICE_PATH}
"""

import unreal
import os
import shutil
from pathlib import Path

# ============================================================
# Configuration
# ============================================================

PROJECT_CONTENT_PATH = "{UE_CONTENT_ROOT}"
TARGET_VOICE_PATH = "{UE_VOICE_PATH}"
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
        shutil.copy2(source_path, dest_path)
        unreal.log(f"Copied: {{source_path}} -> {{dest_path}}")
        return True
    except Exception as e:
        unreal.log_error(f"Failed to copy {{source_path}}: {{e}}")
        return False


def import_audio_as_sound(asset_path: str) -> bool:
    """导入音频为 Sound 资产"""
    try:
        # Ensure the directory exists in UE
        dir_path = str(Path(asset_path).parent)
        unreal.AssetToolsHelpers.get_asset_tools().create_directory(
            dir_path
        )

        # Use AssetTools to import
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
    unreal.log("Starting audio import for {task_name}")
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

        # Step 1: Copy file to project
        if not os.path.exists(source_file):
            unreal.log_error(f"Source file not found: {{source_file}}")
            fail_count += 1
            continue

        if not ensure_dir_exists(TARGET_VOICE_PATH + "/en"):
            fail_count += 1
            continue

        if not copy_audio_to_project(source_file, dest_file):
            fail_count += 1
            continue

        # Step 2: Import as Sound asset
        # Note: UE Python import requires specific setup
        # For now, we copy files. Import manually via Editor or use:
        # unreal.EditorAssetLibrary.import_asset(dest_file)

        success_count += 1

    unreal.log("=" * 60)
    unreal.log(f"Import complete!")
    unreal.log(f"Success: {{success_count}}, Failed: {{fail_count}}")
    unreal.log(f"Audio files copied to: {{PROJECT_CONTENT_PATH}}/{{TARGET_VOICE_PATH}}")
    unreal.log("=" * 60)
    unreal.log("")
    unreal.log("NOTE: After copying, import the WAV files in UE Editor:")
    unreal.log(f"  1. Open UE Editor")
    unreal.log(f"  2. Right-click in Content Browser")
    unreal.log(f"  3. Import to {{TARGET_VOICE_PATH}}")
    unreal.log(f"  4. Or use: unreal.EditorAssetLibrary.import_asset('{{dest_file}}')")


if __name__ == "__main__":
    main()
'''

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(script_content)


# ============================================================
# UE Python Script Generator (BarkSet)
# ============================================================

def generate_ue_script(
    asset_name: str,
    voice_data_path: Path,
    output_path: Path,
) -> None:
    """生成 UE5 Python 脚本 (BarkSet)"""

    script_content = f'''# -*- coding: utf-8 -*-
"""
UE5.6 BarkSet DataAsset Creator for {asset_name}
Generated by GameAssetsTools

Usage in UE Editor:
    import unreal
    unreal.EditorPythonScripting().exec_python_file("{output_path}")

Prerequisites:
1. Run import_audio.py first to import audio files
2. Audio assets should be at: {UE_VOICE_PATH}/en/
"""

import unreal
import json
from pathlib import Path

# ============================================================
# Configuration
# ============================================================

ASSET_NAME = "{asset_name}"
PACKAGE_PATH = "/Voice/GunStoreBoss"
VOICE_DATA_PATH = "{voice_data_path}"
VOICE_DATA = None

# ============================================================
# Load Voice Data
# ============================================================

def load_voice_data():
    """加载语音数据 JSON"""
    global VOICE_DATA
    with open(VOICE_DATA_PATH, encoding="utf-8") as f:
        VOICE_DATA = json.load(f)
    unreal.log(f"Loaded voice data: {{len(VOICE_DATA.get('BarkEntries', []))}} bark entries")


# ============================================================
# Tag Management
# ============================================================

def get_or_create_tag(tag_str: str) -> unreal.GameplayTag:
    """获取或创建 GameplayTag (Npc. prefix)"""
    tag = unreal.GameplayTagManagerExtension.request_gameplay_tag(tag_str, True)
    if not tag.is_valid():
        unreal.log_warning(f"Tag not found or failed to create: {{tag_str}}")
    return tag


# ============================================================
# Asset Creation
# ============================================================

def create_bark_set_asset():
    """创建 BarkSet DataAsset"""
    load_voice_data()

    # Create or find package
    package_name = f"{{PACKAGE_PATH}}/{{ASSET_NAME}}"

    # Check if asset already exists
    existing_asset = unreal.EditorAssetLibrary.find_asset_data(package_name)
    if existing_asset.is_valid():
        unreal.log(f"Asset already exists: {{package_name}}")
        ASSET_NAME_V2 = f"{{ASSET_NAME}}_v2"
        package_name = f"{{PACKAGE_PATH}}/{{ASSET_NAME_V2}}"
        unreal.log(f"Creating as: {{package_name}}")

    # Use AssetTools to create the asset
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    factory = unreal.DataAssetFactory()

    bark_set = asset_tools.create_asset(
        asset_name=ASSET_NAME,
        package_path=PACKAGE_PATH,
        asset_class=unreal.MyBarkSetDataAsset,
        factory=factory,
    )

    if not bark_set:
        unreal.log_error(f"Failed to create BarkSet asset: {{ASSET_NAME}}")
        return None

    unreal.log(f"Setting properties for: {{ASSET_NAME}}")
    bark_set.default_cooldown = VOICE_DATA.get("DefaultCooldown", 2.0)

    # Create bark entries
    bark_entries_list = []
    for entry_data in VOICE_DATA.get("BarkEntries", []):
        entry = unreal.BarkEntry()
        entry.bark_id = unreal.Name(entry_data.get("BarkID", ""))
        entry.weight = entry_data.get("Weight", 1.0)
        entry.probability = entry_data.get("Probability", 1.0)
        entry.cooldown = entry_data.get("Cooldown", 3.0)
        entry.volume_multiplier = entry_data.get("VolumeMultiplier", 1.0)
        entry.pitch_multiplier = entry_data.get("PitchMultiplier", 1.0)
        entry.min_distance = entry_data.get("MinDistance", 0.0)
        entry.max_distance = entry_data.get("MaxDistance", 10000.0)
        entry.b_can_play_while_moving = entry_data.get("bCanPlayWhileMoving", True)
        entry.priority = entry_data.get("Priority", 0)

        # Set subtitle texts
        for text in entry_data.get("SubtitleTexts", []):
            if text:
                entry.subtitle_texts.append(unreal.Text.from_string(text))

        # Set required tags (Npc.Context.*)
        for tag_str in entry_data.get("RequiredTags", []):
            tag = get_or_create_tag(tag_str)
            if tag.is_valid():
                entry.required_tags.add_tag(tag)

        # Set optional tags (Npc.Emotion.*)
        for tag_str in entry_data.get("OptionalTags", []):
            tag = get_or_create_tag(tag_str)
            if tag.is_valid():
                entry.optional_tags.add_tag(tag)

        # Set VoiceLines (audio assets)
        for audio_path in entry_data.get("VoiceLines", []):
            if audio_path:
                sound_asset = unreal.EditorAssetLibrary.load_asset(audio_path)
                if sound_asset:
                    entry.voice_lines.append(sound_asset)
                else:
                    unreal.log_warning(f"Audio asset not found: {{audio_path}}")

        unreal.log(f"  Created bark entry: {{entry.bark_id}}")
        bark_entries_list.append(entry)

    bark_set.bark_entries = bark_entries_list

    # Save asset
    unreal.EditorAssetLibrary.save_asset(package_name)
    unreal.log(f"Saved BarkSet: {{package_name}}")

    return bark_set


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":
    create_bark_set_asset()
    unreal.log("Done!")
'''

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(script_content)


# ============================================================
# Main Export Function
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="Generate UE5.6 BarkSet for GunStoreBoss (Weapon Shop Keeper)"
    )
    parser.add_argument("--sample-csv", action="store_true",
                        help="Use sample CSV instead of database")
    parser.add_argument("--output", type=str,
                        help="Output directory")

    args = parser.parse_args()

    # Determine output directory
    output_dir = Path(args.output) if args.output else OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load voice data
    voice_lines = []
    source_type = ""

    if args.sample_csv:
        voice_lines = load_from_csv(SAMPLE_CSV_PATH)
        source_type = "CSV"
        task_name = SAMPLE_CSV_PATH.stem
    else:
        db_data = load_from_database(GUNSTORE_TASK_NAME)
        if db_data:
            voice_lines = db_data["voice_lines"]
            source_type = "Database"
            task_name = db_data["task"]["name"]
        else:
            print("Falling back to sample CSV...")
            voice_lines = load_from_csv(SAMPLE_CSV_PATH)
            source_type = "CSV (fallback)"
            task_name = SAMPLE_CSV_PATH.stem

    if not voice_lines:
        print("Error: No voice data loaded.")
        return 1

    print(f"Loaded {len(voice_lines)} voice lines from {source_type}")

    # Generate BarkSet (English only)
    asset_name = f"{GUNSTORE_CHARACTER_CONFIG['character_name']}BarkSet"
    bark_set = generate_bark_set(voice_lines, GUNSTORE_CHARACTER_CONFIG)

    # Save BarkSet JSON
    bark_set_path = output_dir / f"{asset_name}.json"
    with open(bark_set_path, "w", encoding="utf-8") as f:
        json.dump(bark_set, f, ensure_ascii=False, indent=2)
    print(f"Saved BarkSet: {bark_set_path}")

    # Save voice data JSON
    voice_data_path = output_dir / f"{asset_name}_voice_data.json"
    voice_data_full = {
        "Metadata": bark_set["Metadata"],
        "BarkEntries": bark_set["BarkEntries"],
        "SourceLines": voice_lines,
    }
    with open(voice_data_path, "w", encoding="utf-8") as f:
        json.dump(voice_data_full, f, ensure_ascii=False, indent=2)
    print(f"Saved Voice Data: {voice_data_path}")

    # Generate emotion config
    emotion_config = generate_emotion_config(voice_lines)
    emotion_config_path = output_dir / f"{asset_name}_emotion_config.json"
    with open(emotion_config_path, "w", encoding="utf-8") as f:
        json.dump(emotion_config, f, ensure_ascii=False, indent=2)
    print(f"Saved Emotion Config: {emotion_config_path}")

    # Generate UE audio import script
    import_audio_script_path = output_dir / f"{asset_name}_import_audio.py"
    generate_ue_audio_import_script(voice_lines, task_name, import_audio_script_path)
    print(f"Saved Audio Import Script: {import_audio_script_path}")

    # Generate UE Python script (BarkSet)
    ue_script_path = output_dir / f"{asset_name}_create_asset.py"
    generate_ue_script(asset_name, voice_data_path, ue_script_path)
    print(f"Saved UE Script: {ue_script_path}")

    # Print summary
    print("\n" + "=" * 60)
    print(f"GunStoreBoss BarkSet Generation Complete!")
    print("=" * 60)
    print(f"Asset Name: {asset_name}")
    print(f"Output Directory: {output_dir}")
    print(f"Total Bark Entries: {len(bark_set['BarkEntries'])} (English only)")
    print(f"UE Voice Path: {UE_VOICE_PATH}")
    print("\nGenerated Files:")
    print(f"  1. {bark_set_path.name} - Main BarkSet configuration")
    print(f"  2. {voice_data_path.name} - Voice data for UE import")
    print(f"  3. {emotion_config_path.name} - Emotion tag mapping")
    print(f"  4. {import_audio_script_path.name} - Audio import script")
    print(f"  5. {ue_script_path.name} - BarkSet creation script")
    print("\nSteps to use in UE5:")
    print(f"  1. Run import_audio.py to copy audio files to project")
    print(f"  2. Import WAV files in UE Editor to {UE_VOICE_PATH}")
    print(f"  3. Run create_asset.py to create BarkSet DataAsset")

    return 0


if __name__ == "__main__":
    sys.exit(main())
