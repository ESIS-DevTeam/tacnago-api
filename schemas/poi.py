from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class POIBase(BaseModel):
    name: str
    description: Optional[str] = None
    address: Optional[str] = None
    image_url: Optional[str] = None
    latitude: float
    longitude: float
    category_id: Optional[int] = None


class POICreate(POIBase):
    category_name: Optional[str] = None


class POIUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    address: Optional[str] = None
    image_url: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    category_id: Optional[int] = None
    category_name: Optional[str] = None


class POIResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    address: Optional[str] = None
    image_url: Optional[str] = None
    latitude: float
    longitude: float
    category_id: Optional[int] = None
    category: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True
