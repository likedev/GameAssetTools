from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Column, Integer, Text, String, DateTime, DECIMAL, Enum as SAEnum
from sqlalchemy.dialects.mysql import JSON
import enum


class Base(DeclarativeBase):
    pass


class GameAsset(Base):
    __tablename__ = "game_assets"

    id = Column(Integer, primary_key=True)
    title = Column(String(255))
    file_path = Column(Text)
    web_url = Column(String(1024))
    software = Column(JSON)
    file_type = Column(String(255))
    note = Column(Text)
    keywords = Column(JSON)
    meta = Column(JSON)
    score = Column(DECIMAL(10, 2))
    ctime = Column(DateTime)
    file_extension = Column(JSON)
    src = Column(Integer)
    price = Column(Integer)
    license = Column(Integer)
    pics = Column(JSON)
    pics_local = Column(JSON)
    preview = Column(String(2048))


class FmTag(Base):
    __tablename__ = "fm_tags"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    icon = Column(Text)


class FmFile(Base):
    __tablename__ = "fm_files"

    id = Column(Integer, primary_key=True)
    path = Column(Text, nullable=False)
    alias = Column(String(255), nullable=False)
    tags = Column(String(255))


# ---- TTS ----

class TtsVoiceStatus(enum.Enum):
    PENDING = "pending"     # 未生成
    DONE = "done"           # 已生成
    APPROVED = "approved"   # 满意


class TtsTask(Base):
    """一个 CSV 文件对应一个 TTS 任务"""
    __tablename__ = "tts_tasks"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False, unique=True)          # 任务名 / CSV 文件名
    csv_path = Column(Text, nullable=False)                          # CSV 文件的完整路径
    base_dir = Column(Text, nullable=False)                          # 声音文件存放目录 F:/audio/{name}/
    spk_prompt = Column(Text)                                       # 音色参考音频路径
    created_at = Column(DateTime)
    updated_at = Column(DateTime)


class TtsVoiceLine(Base):
    """CSV 中的一行语音数据"""
    __tablename__ = "tts_voice_lines"

    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, nullable=False, index=True)
    row_index = Column(Integer, nullable=False)                      # CSV 行号
    en_text = Column(Text)                                           # 英文语音文字
    zh_text = Column(Text)                                           # 中文语音文字
    emotion = Column(String(255))                                    # 情感向量
    temperature = Column(String(50))                                 # temperature 设置
    en_audio = Column(Text)                                          # 英文 wav 相对路径（相对于 task.base_dir）
    zh_audio = Column(Text)                                           # 中文 wav 相对路径
    en_status = Column(String(20), default="pending")                 # pending / done / approved
    zh_status = Column(String(20), default="pending")
    created_at = Column(DateTime)
    updated_at = Column(DateTime)

