from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class AdminVideoCreate(BaseModel):
    youtube_video_id: str = Field(min_length=11, max_length=20)
    category_id: str = Field(min_length=1, max_length=36)
    title: Optional[str] = Field(default=None, max_length=220)
    description: Optional[str] = None
    source_credibility_note: Optional[str] = Field(default=None, max_length=240)
    disclaimer: Optional[str] = Field(default=None, max_length=360)
    is_featured: bool = False
    is_published: bool = True


class AdminVideoUpdate(BaseModel):
    category_id: Optional[str] = Field(default=None, min_length=1, max_length=36)
    title: Optional[str] = Field(default=None, min_length=2, max_length=220)
    description: Optional[str] = None
    source_credibility_note: Optional[str] = Field(default=None, max_length=240)
    disclaimer: Optional[str] = Field(default=None, max_length=360)
    is_featured: Optional[bool] = None
    is_published: Optional[bool] = None
    refresh_metadata: bool = False
