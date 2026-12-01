from sqlalchemy.orm import Session
from typing import Optional
from repositories.poi_repo import POIRepository
from repositories.category_repo import CategoryRepository
from schemas.category import CategoryCreate
from schemas.poi import POICreate, POIUpdate, POIResponse


class POIService:
    def __init__(self, db: Session):
        self.repo = POIRepository(db)
        self.category_repo = CategoryRepository(db)
        self.db = db

    def _resolve_category_id(
        self,
        category_id: Optional[int],
        category_name: Optional[str],
    ) -> Optional[int]:
        if category_id is not None:
            cat = self.category_repo.get_by_id(category_id)
            if not cat:
                raise ValueError(f"No se encontró la categoría con id {category_id}.")
            return cat.id

        if category_name and category_name.strip():
            clean_name = category_name.strip()
            cat = self.category_repo.get_by_name(clean_name)
            if not cat:
                cat = self.category_repo.create(
                    CategoryCreate(name=clean_name, description=None)
                )
            return cat.id

        return None

    def create_poi(self, data: POICreate) -> POIResponse:
        category_id = self._resolve_category_id(data.category_id, data.category_name)
        poi = self.repo.create(data, category_id=category_id)
        return self._format_poi_response(poi)

    def list_pois(
        self,
        search: Optional[str] = None,
        category: Optional[str] = None,
        paginate: bool = False,
        page: int = 1,
        page_size: int = 10,
    ):
        if paginate:
            pois, total = self.repo.get_all(
                search=search,
                category=category,
                paginate=True,
                page=page,
                page_size=page_size,
            )
            return [self._format_poi_response(p) for p in pois], total

        pois = self.repo.get_all(
            search=search,
            category=category,
            paginate=False,
        )
        return [self._format_poi_response(p) for p in pois]

    def get_by_id(self, id: int) -> Optional[POIResponse]:
        poi = self.repo.get_by_id(id)
        if not poi:
            return None
        return self._format_poi_response(poi)

    def update_poi(self, id: int, data: POIUpdate) -> Optional[POIResponse]:
        existing = self.repo.get_by_id(id)
        if not existing:
            return None

        category_id = self._resolve_category_id(data.category_id, data.category_name)
        updated = self.repo.update(id, data, category_id=category_id)
        return self._format_poi_response(updated)

    def delete_poi(self, id: int):
        return self.repo.delete(id)

    @staticmethod
    def format_poi_response(poi) -> POIResponse:
        category_name = poi.category.name if poi.category else None
        return POIResponse(
            id=poi.id,
            name=poi.name,
            description=poi.description,
            address=poi.address,
            image_url=poi.image_url,
            latitude=poi.latitude,
            longitude=poi.longitude,
            category_id=poi.category_id,
            category=category_name,
            created_at=poi.created_at,
        )

    def _format_poi_response(self, poi) -> POIResponse:
        return self.format_poi_response(poi)
