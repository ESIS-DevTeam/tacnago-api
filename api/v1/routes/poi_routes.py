from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from typing import Optional, Union

from db.base import SessionLocal
from schemas.poi import POICreate, POIUpdate, POIResponse
from schemas.pagination_schema import Paginate
from services.poi_service import POIService
from utils.pagination import create_paginated_response, should_paginate

router = APIRouter(tags=["POIs"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_poi_service(db: Session = Depends(get_db)) -> POIService:
    return POIService(db)


@router.post("/", response_model=POIResponse)
def create_poi(
    data: POICreate,
    service: POIService = Depends(get_poi_service),
):
    try:
        return service.create_poi(data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/", response_model=Union[list[POIResponse], Paginate[POIResponse]])
def list_pois(
    request: Request,
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    page: Optional[int] = Query(None, ge=1),
    page_size: Optional[int] = Query(None, ge=1, le=100),
    service: POIService = Depends(get_poi_service),
):
    if should_paginate(page, page_size):
        items, total = service.list_pois(
            search=search,
            category=category,
            paginate=True,
            page=page,
            page_size=page_size,
        )
        base_url = f"{request.url.scheme}://{request.url.netloc}"
        path = str(request.url.path)
        params = {"search": search, "category": category}
        return create_paginated_response(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            base_url=base_url,
            path=path,
            query_params=params,
        )
    return service.list_pois(search=search, category=category, paginate=False)


@router.get("/{id}", response_model=POIResponse)
def get_poi_by_id(
    id: int,
    service: POIService = Depends(get_poi_service),
):
    poi = service.get_by_id(id)
    if not poi:
        raise HTTPException(status_code=404, detail="POI no encontrado")
    return poi


@router.put("/{id}", response_model=POIResponse)
def update_poi(
    id: int,
    data: POIUpdate,
    service: POIService = Depends(get_poi_service),
):
    try:
        poi = service.update_poi(id, data)
        if not poi:
            raise HTTPException(status_code=404, detail="POI no encontrado")
        return poi
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{id}")
def delete_poi(
    id: int,
    service: POIService = Depends(get_poi_service),
):
    poi = service.delete_poi(id)
    if not poi:
        raise HTTPException(status_code=404, detail="POI no encontrado")
    return {"success": True, "id": id}
