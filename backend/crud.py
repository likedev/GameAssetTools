from __future__ import annotations

from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import Session

from backend.models import GameAsset, FmTag, FmFile, TtsTask, TtsVoiceLine
from backend.search_expr import parse_search_tree
from backend.path_map import to_file_url


def _tree_to_sa(node, term_expr_factory):
    if node is None:
        return None
    kind = node[0]
    if kind == "WORD":
        return term_expr_factory(node[1])
    if kind == "AND":
        a = _tree_to_sa(node[1], term_expr_factory)
        b = _tree_to_sa(node[2], term_expr_factory)
        if a is None:
            return b
        if b is None:
            return a
        return and_(a, b)
    if kind == "OR":
        a = _tree_to_sa(node[1], term_expr_factory)
        b = _tree_to_sa(node[2], term_expr_factory)
        if a is None:
            return b
        if b is None:
            return a
        return or_(a, b)
    return None


def search_game_assets(db: Session, q: str | None, limit: int = 200, offset: int = 0):
    stmt = select(GameAsset)

    q = (q or "").strip()
    if q:
        tree = parse_search_tree(q)

        def term_expr(tok: str):
            like = f"%{tok}%"
            return or_(GameAsset.title.like(like), GameAsset.note.like(like))

        where_expr = _tree_to_sa(tree, term_expr)
        if where_expr is not None:
            stmt = stmt.where(where_expr)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

    # MySQL does not support "NULLS LAST" in ORDER BY.
    stmt = stmt.order_by(
        func.coalesce(GameAsset.score, -1).desc(),
        func.coalesce(GameAsset.ctime, "1970-01-01").desc(),
    )

    stmt = stmt.limit(limit).offset(offset)
    items = list(db.execute(stmt).scalars().all())

    # Convert local paths to browser-loadable URLs.
    # Compatibility with old Qt logic:
    # - If pics_local exists and preview is empty -> use pics_local[0] as preview.
    for it in items:
        # pics_local: always map entries first
        pics_local = getattr(it, "pics_local", None)
        if isinstance(pics_local, list):
            mapped = [to_file_url(p) for p in pics_local]
            it.pics_local = mapped

            if mapped and not getattr(it, "preview", None):
                it.preview = mapped[0]

        # preview: if present, map it too (and it should override fallback above)
        if getattr(it, "preview", None):
            it.preview = to_file_url(it.preview)

    return items, total


# ---- file manager ----

def list_tags(db: Session):
    return list(db.execute(select(FmTag).order_by(FmTag.id.desc())).scalars().all())


def create_tag(db: Session, name: str, icon: str | None):
    tag = FmTag(name=name, icon=icon)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


def update_tag(db: Session, tag_id: int, name: str, icon: str | None):
    tag = db.get(FmTag, tag_id)
    if not tag:
        return None
    tag.name = name
    tag.icon = icon
    db.commit()
    db.refresh(tag)
    return tag


def delete_tag(db: Session, tag_id: int):
    tag = db.get(FmTag, tag_id)
    if not tag:
        return False
    db.delete(tag)
    db.commit()
    return True


def list_files(db: Session):
    return list(db.execute(select(FmFile).order_by(FmFile.id.desc())).scalars().all())


def create_file(db: Session, path: str, alias: str, tags: str | None):
    f = FmFile(path=path, alias=alias, tags=tags)
    db.add(f)
    db.commit()
    db.refresh(f)
    return f


def update_file(db: Session, file_id: int, path: str, alias: str, tags: str | None):
    f = db.get(FmFile, file_id)
    if not f:
        return None
    f.path = path
    f.alias = alias
    f.tags = tags
    db.commit()
    db.refresh(f)
    return f


def delete_file(db: Session, file_id: int):
    f = db.get(FmFile, file_id)
    if not f:
        return False
    db.delete(f)
    db.commit()
    return True


# ---- TTS ----

def list_tts_tasks(db: Session):
    return list(db.execute(select(TtsTask).order_by(TtsTask.id.desc())).scalars().all())


def create_tts_task(db: Session, name: str, csv_path: str, base_dir: str, spk_prompt: str | None = None):
    task = TtsTask(name=name, csv_path=csv_path, base_dir=base_dir, spk_prompt=spk_prompt)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def delete_tts_task(db: Session, task_id: int):
    task = db.get(TtsTask, task_id)
    if not task:
        return False
    db.delete(task)
    db.commit()
    return True


def list_tts_voice_lines(db: Session, task_id: int):
    return list(
        db.execute(
            select(TtsVoiceLine)
            .where(TtsVoiceLine.task_id == task_id)
            .order_by(TtsVoiceLine.row_index)
        ).scalars().all()
    )


def upsert_tts_voice_lines(db: Session, task_id: int, rows: list[dict]):
    """根据 task_id + row_index 批量 upsert voice lines。"""
    for row in rows:
        existing = db.execute(
            select(TtsVoiceLine).where(
                TtsVoiceLine.task_id == task_id,
                TtsVoiceLine.row_index == row["row_index"],
            )
        ).scalar_one_or_none()

        if existing:
            for key in ("en_text", "zh_text", "emotion", "temperature"):
                if key in row:
                    setattr(existing, key, row[key])
        else:
            line = TtsVoiceLine(task_id=task_id, **row)
            db.add(line)

    db.commit()


def upsert_tts_voice_lines_with_status(db: Session, task_id: int, rows: list[dict]):
    """根据 task_id + row_index 批量 upsert voice lines，保留现有状态"""
    for row in rows:
        existing = db.execute(
            select(TtsVoiceLine).where(
                TtsVoiceLine.task_id == task_id,
                TtsVoiceLine.row_index == row["row_index"],
            )
        ).scalar_one_or_none()

        if existing:
            for key in ("en_text", "zh_text", "emotion", "temperature"):
                if key in row:
                    setattr(existing, key, row[key])
            # 保留现有状态和音频
        else:
            line = TtsVoiceLine(task_id=task_id, **row)
            db.add(line)

    db.commit()


def update_voice_line_audio(
    db: Session,
    line_id: int,
    *,
    en_audio: str | None = None,
    zh_audio: str | None = None,
    en_status: str | None = None,
    zh_status: str | None = None,
):
    line = db.get(TtsVoiceLine, line_id)
    if not line:
        return None
    if en_audio is not None:
        line.en_audio = en_audio
    if zh_audio is not None:
        line.zh_audio = zh_audio
    if en_status is not None:
        line.en_status = en_status
    if zh_status is not None:
        line.zh_status = zh_status
    db.commit()
    db.refresh(line)
    return line


def update_voice_line_status(
    db: Session,
    line_id: int,
    *,
    en_status: str | None = None,
    zh_status: str | None = None,
):
    line = db.get(TtsVoiceLine, line_id)
    if not line:
        return None
    if en_status is not None:
        line.en_status = en_status
    if zh_status is not None:
        line.zh_status = zh_status
    db.commit()
    db.refresh(line)
    return line


def update_voice_line_params(
    db: Session,
    line_id: int,
    *,
    emotion: str | None = None,
    temperature: str | None = None,
):
    """更新单条语音的情感和温度参数"""
    line = db.get(TtsVoiceLine, line_id)
    if not line:
        return None
    if emotion is not None:
        line.emotion = emotion
    if temperature is not None:
        line.temperature = temperature
    db.commit()
    db.refresh(line)
    return line


def update_voice_line_text(
    db: Session,
    line_id: int,
    *,
    en_text: str | None = None,
    zh_text: str | None = None,
):
    """更新单条语音的文字内容"""
    line = db.get(TtsVoiceLine, line_id)
    if not line:
        return None
    if en_text is not None:
        line.en_text = en_text
    if zh_text is not None:
        line.zh_text = zh_text
    db.commit()
    db.refresh(line)
    return line
