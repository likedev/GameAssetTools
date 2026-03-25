from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session

from backend.db_mysql import get_db
from backend import crud
from backend.schemas import PaginatedGameAssets, GameAssetOut
from backend.models import GameAsset

router = APIRouter(tags=["assets"])


@router.get("/assets", response_model=PaginatedGameAssets)
def list_assets(
    q: str | None = Query(default=None, description="search expr, supports | & ()"),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    items, total = crud.search_game_assets(db, q=q, limit=limit, offset=offset)
    return {"items": items, "total": total}


@router.get("/assets/{asset_id}", response_model=GameAssetOut)
def get_asset(asset_id: int, db: Session = Depends(get_db)):
    obj = db.get(GameAsset, asset_id)
    if not obj:
        raise HTTPException(status_code=404, detail="asset not found")
    return obj

