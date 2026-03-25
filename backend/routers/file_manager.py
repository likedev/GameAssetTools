from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.db_mysql import get_db
from backend import crud
from backend.schemas import (
    FmTagOut, FmTagCreate, FmTagUpdate,
    FmFileOut, FmFileCreate, FmFileUpdate,
)
from backend.path_map import to_file_url

router = APIRouter(tags=["file_manager"])


# ---- tags ----

@router.get("/fm/tags", response_model=list[FmTagOut])
def get_tags(db: Session = Depends(get_db)):
    items = crud.list_tags(db)
    # icon 是本地预览图标路径：转换成前端可加载的 URL
    for it in items:
        if getattr(it, "icon", None):
            it.icon = to_file_url(it.icon)
    return items


@router.post("/fm/tags", response_model=FmTagOut)
def create_tag(payload: FmTagCreate, db: Session = Depends(get_db)):
    obj = crud.create_tag(db, name=payload.name, icon=payload.icon)
    if getattr(obj, "icon", None):
        obj.icon = to_file_url(obj.icon)
    return obj


@router.put("/fm/tags/{tag_id}", response_model=FmTagOut)
def update_tag(tag_id: int, payload: FmTagUpdate, db: Session = Depends(get_db)):
    obj = crud.update_tag(db, tag_id=tag_id, name=payload.name, icon=payload.icon)
    if not obj:
        raise HTTPException(status_code=404, detail="tag not found")
    if getattr(obj, "icon", None):
        obj.icon = to_file_url(obj.icon)
    return obj


@router.delete("/fm/tags/{tag_id}")
def delete_tag(tag_id: int, db: Session = Depends(get_db)):
    ok = crud.delete_tag(db, tag_id=tag_id)
    return {"ok": ok}


# ---- files ----

@router.get("/fm/files", response_model=list[FmFileOut])
def get_files(db: Session = Depends(get_db)):
    return crud.list_files(db)


@router.post("/fm/files", response_model=FmFileOut)
def create_file(payload: FmFileCreate, db: Session = Depends(get_db)):
    return crud.create_file(db, path=payload.path, alias=payload.alias, tags=payload.tags)


@router.put("/fm/files/{file_id}", response_model=FmFileOut)
def update_file(file_id: int, payload: FmFileUpdate, db: Session = Depends(get_db)):
    obj = crud.update_file(db, file_id=file_id, path=payload.path, alias=payload.alias, tags=payload.tags)
    if not obj:
        raise HTTPException(status_code=404, detail="file not found")
    return obj


@router.delete("/fm/files/{file_id}")
def delete_file(file_id: int, db: Session = Depends(get_db)):
    ok = crud.delete_file(db, file_id=file_id)
    return {"ok": ok}
