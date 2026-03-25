"""TTS 任务管理 API"""
from __future__ import annotations

import os

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.db_mysql import get_db
from backend import crud
from backend.models import TtsTask
from backend.schemas import (
    TtsTaskOut, TtsTaskCreate,
    TtsVoiceLineOut, TtsVoiceLineUpdateStatus,
    TtsVoiceLineUpdateParams, TtsVoiceLineUpdateText,
)
from backend.path_map import to_file_url

router = APIRouter(tags=["tts"])

AUDIO_BASE = "F:/audio"  # 声音文件基目录


def _voice_line_to_out(line, base_dir: str | None = None) -> TtsVoiceLineOut:
    """将 ORM 对象转成 schema，并把相对路径转成前端可加载 URL。"""
    out = TtsVoiceLineOut.model_validate(line)

    if line.en_audio and base_dir:
        out.en_audio_url = to_file_url(os.path.join(base_dir, line.en_audio))
    elif line.en_audio:
        out.en_audio_url = to_file_url(line.en_audio)

    if line.zh_audio and base_dir:
        out.zh_audio_url = to_file_url(os.path.join(base_dir, line.zh_audio))
    elif line.zh_audio:
        out.zh_audio_url = to_file_url(line.zh_audio)

    return out


def _get_task_base_dir(db: Session, task_id: int) -> str | None:
    task = db.get(TtsTask, task_id)
    return task.base_dir if task else None


# ---- 任务管理 ----

@router.get("/tts/tasks", response_model=list[TtsTaskOut])
def list_tasks(db: Session = Depends(get_db)):
    return crud.list_tts_tasks(db)


@router.post("/tts/tasks", response_model=TtsTaskOut)
def create_task(payload: TtsTaskCreate, db: Session = Depends(get_db)):
    """创建一个 TTS 任务，同时解析 CSV 并入库 voice lines。"""
    import csv

    from sqlalchemy import select

    # 检查是否已存在同名任务
    existing = db.execute(
        select(TtsTask).where(TtsTask.name == payload.name)
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Task already exists")

    # 计算 base_dir
    safe_name = payload.name.replace("/", "_").replace("\\", "_")
    base_dir = os.path.join(AUDIO_BASE, safe_name)

    # 创建任务记录
    task = crud.create_tts_task(
        db,
        name=payload.name,
        csv_path=payload.csv_path,
        base_dir=base_dir,
        spk_prompt=payload.spk_prompt,
    )

    # 解析 CSV 并 upsert voice lines
    rows = []
    row_idx = 0
    try:
        with open(payload.csv_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                row_idx += 1
                rows.append({
                    "row_index": row_idx,
                    "en_text": row.get("en_text", "").strip() or None,
                    "zh_text": row.get("zh_text", "").strip() or None,
                    "emotion": row.get("emotion", "").strip() or None,
                    "temperature": row.get("temperature", "").strip() or None,
                    "en_status": "pending",
                    "zh_status": "pending",
                })
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"CSV not found: {payload.csv_path}")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"CSV parse error: {e}")

    if rows:
        crud.upsert_tts_voice_lines(db, task.id, rows)

    return task


@router.delete("/tts/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db)):
    ok = crud.delete_tts_task(db, task_id)
    return {"ok": ok}


@router.patch("/tts/tasks/{task_id}")
def update_task(task_id: int, payload: dict = Body(...), db: Session = Depends(get_db)):
    """更新任务属性，如音色参考音频。"""
    task = db.get(TtsTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if "spk_prompt" in payload:
        task.spk_prompt = payload["spk_prompt"]
        db.commit()
        db.refresh(task)
    return task


# ---- Voice Lines ----

@router.get("/tts/tasks/{task_id}/lines", response_model=list[TtsVoiceLineOut])
def list_lines(task_id: int, db: Session = Depends(get_db)):
    lines = crud.list_tts_voice_lines(db, task_id)
    task = db.get(TtsTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return [_voice_line_to_out(line, base_dir=task.base_dir) for line in lines]


@router.patch("/tts/lines/{line_id}/audio")
def update_line_audio(
    line_id: int,
    en_audio: str | None = Query(None),
    zh_audio: str | None = Query(None),
    en_status: str | None = Query(None),
    zh_status: str | None = Query(None),
    db: Session = Depends(get_db),
):
    line = crud.update_voice_line_audio(
        db, line_id,
        en_audio=en_audio, zh_audio=zh_audio,
        en_status=en_status, zh_status=zh_status,
    )
    if not line:
        raise HTTPException(status_code=404, detail="Line not found")
    return {"ok": True}


@router.patch("/tts/lines/{line_id}/status", response_model=TtsVoiceLineOut)
def update_line_status(
    line_id: int,
    payload: TtsVoiceLineUpdateStatus,
    db: Session = Depends(get_db),
):
    line = crud.update_voice_line_status(
        db, line_id,
        en_status=payload.en_status,
        zh_status=payload.zh_status,
    )
    if not line:
        raise HTTPException(status_code=404, detail="Line not found")

    base_dir = _get_task_base_dir(db, line.task_id)
    return _voice_line_to_out(line, base_dir=base_dir)


@router.patch("/tts/lines/{line_id}/params", response_model=TtsVoiceLineOut)
def update_line_params(
    line_id: int,
    payload: TtsVoiceLineUpdateParams,
    db: Session = Depends(get_db),
):
    """更新单条语音的情感和温度参数"""
    line = crud.update_voice_line_params(
        db, line_id,
        emotion=payload.emotion,
        temperature=payload.temperature,
    )
    if not line:
        raise HTTPException(status_code=404, detail="Line not found")

    base_dir = _get_task_base_dir(db, line.task_id)
    return _voice_line_to_out(line, base_dir=base_dir)


@router.patch("/tts/lines/{line_id}/text", response_model=TtsVoiceLineOut)
def update_line_text(
    line_id: int,
    payload: TtsVoiceLineUpdateText,
    db: Session = Depends(get_db),
):
    """更新单条语音的文字内容"""
    line = crud.update_voice_line_text(
        db, line_id,
        en_text=payload.en_text,
        zh_text=payload.zh_text,
    )
    if not line:
        raise HTTPException(status_code=404, detail="Line not found")

    base_dir = _get_task_base_dir(db, line.task_id)
    return _voice_line_to_out(line, base_dir=base_dir)


@router.post("/tts/tasks/{task_id}/reload-csv", response_model=TtsTaskOut)
def reload_csv(task_id: int, db: Session = Depends(get_db)):
    """重新从 CSV 文件导入数据（保留现有状态）"""
    import csv

    task = db.get(TtsTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    csv_path = task.csv_path
    if not os.path.exists(csv_path):
        raise HTTPException(status_code=404, detail=f"CSV not found: {csv_path}")

    # 读取现有状态，用于合并
    existing_lines = crud.list_tts_voice_lines(db, task_id)
    existing_status = {(l.row_index, "en"): l.en_status for l in existing_lines}
    existing_status.update({(l.row_index, "zh"): l.zh_status for l in existing_lines})
    existing_audio = {(l.row_index, "en"): l.en_audio for l in existing_lines}
    existing_audio.update({(l.row_index, "zh"): l.zh_audio for l in existing_lines})

    # 解析 CSV
    rows = []
    row_idx = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row_idx += 1
            en_status = existing_status.get((row_idx, "en"), "pending")
            zh_status = existing_status.get((row_idx, "zh"), "pending")
            en_audio = existing_audio.get((row_idx, "en"))
            zh_audio = existing_audio.get((row_idx, "zh"))

            rows.append({
                "row_index": row_idx,
                "en_text": row.get("en_text", "").strip() or None,
                "zh_text": row.get("zh_text", "").strip() or None,
                "emotion": row.get("emotion", "").strip() or None,
                "temperature": row.get("temperature", "").strip() or None,
                "en_status": en_status,
                "zh_status": zh_status,
                "en_audio": en_audio,
                "zh_audio": zh_audio,
            })

    # 批量 upsert
    if rows:
        crud.upsert_tts_voice_lines_with_status(db, task_id, rows)

    db.refresh(task)
    return task


@router.get("/tts/tasks/{task_id}/stats")
def task_stats(task_id: int, db: Session = Depends(get_db)):
    """返回每个状态的统计数量。"""
    lines = crud.list_tts_voice_lines(db, task_id)
    total = len(lines)
    pending = sum(1 for l in lines if l.en_status == "pending" or l.zh_status == "pending")
    done = sum(1 for l in lines if l.en_status == "done" or l.zh_status == "done")
    approved = sum(1 for l in lines if l.en_status == "approved" and l.zh_status == "approved")
    return {"total": total, "pending": pending, "done": done, "approved": approved}
