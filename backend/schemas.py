from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


class GameAssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: Optional[str] = None
    file_path: Optional[str] = None
    web_url: Optional[str] = None
    software: Optional[Any] = None
    file_type: Optional[str] = None
    note: Optional[str] = None
    keywords: Optional[Any] = None
    meta: Optional[Any] = None
    score: Optional[Decimal] = None
    ctime: Optional[datetime] = None
    file_extension: Optional[Any] = None
    src: Optional[int] = None
    price: Optional[int] = None
    license: Optional[int] = None
    pics: Optional[Any] = None
    pics_local: Optional[Any] = None
    preview: Optional[str] = None


class PaginatedGameAssets(BaseModel):
    items: list[GameAssetOut]
    total: int


class FmTagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    icon: str | None = None


class FmTagCreate(BaseModel):
    name: str
    icon: str | None = None


class FmTagUpdate(BaseModel):
    name: str
    icon: str | None = None


class FmFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    path: str
    alias: str
    tags: str | None = None


class FmFileCreate(BaseModel):
    path: str
    alias: str
    tags: str | None = None


class FmFileUpdate(BaseModel):
    path: str
    alias: str
    tags: str | None = None


# ---- TTS ----

class TtsTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    csv_path: str
    base_dir: str
    spk_prompt: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TtsTaskCreate(BaseModel):
    name: str
    csv_path: str
    spk_prompt: str | None = None


class TtsVoiceLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    row_index: int
    en_text: str | None = None
    zh_text: str | None = None
    emotion: str | None = None
    temperature: str | None = None
    en_audio: str | None = None   # 相对路径，转成 URL 后返回
    zh_audio: str | None = None
    en_status: str = "pending"
    zh_status: str = "pending"
    created_at: datetime | None = None
    updated_at: datetime | None = None

    # 前端需要的完整 URL 字段（非 DB 字段，由 API 层补充）
    en_audio_url: str | None = None
    zh_audio_url: str | None = None


class TtsVoiceLineUpdateStatus(BaseModel):
    en_status: str | None = None
    zh_status: str | None = None


class TtsVoiceLineUpdateParams(BaseModel):
    """更新单条语音的参数（情感、温度）"""
    emotion: str | None = None
    temperature: str | None = None


class TtsVoiceLineUpdateText(BaseModel):
    """更新单条语音的文字内容"""
    en_text: str | None = None
    zh_text: str | None = None

