from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_
from typing import Optional
from db.models.poi import POI
from db.models.category import Category
from schemas.poi import POICreate, POIUpdate


class POIRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, data: POICreate, category_id: Optional[int] = None) -> POI:
        payload = data.model_dump(exclude={"category_name"})
        if category_id is not None:
            payload["category_id"] = category_id
        poi = POI(**payload)
        self.db.add(poi)
        self.db.commit()
        return self.get_by_id(poi.id)

    def get_all(
        self,
        search: Optional[str] = None,
        category: Optional[str] = None,
        paginate: bool = False,
        page: int = 1,
        page_size: int = 10,
    ):
        query = self.db.query(POI).options(joinedload(POI.category))

        if category and category.lower() != "todas":
            query = query.join(POI.category).filter(Category.name.ilike(category))

        if search:
            s = f"%{search}%"
            query = query.filter(
                or_(
                    POI.name.ilike(s),
                    POI.description.ilike(s),
                    POI.address.ilike(s),
                )
            )

        query = query.order_by(POI.id.asc())

        if not paginate:
            return query.all()

        total = query.count()
        offset = (page - 1) * page_size
        items = query.offset(offset).limit(page_size).all()
        return items, total

    def get_by_id(self, id: int) -> Optional[POI]:
        return (
            self.db.query(POI)
            .options(joinedload(POI.category))
            .filter(POI.id == id)
            .first()
        )

    def get_by_name(self, name: str) -> Optional[POI]:
        return (
            self.db.query(POI)
            .options(joinedload(POI.category))
            .filter(POI.name.ilike(name.strip()))
            .first()
        )

    def get_or_create_by_name(
        self,
        name: str,
        latitude: float = 0.0,
        longitude: float = 0.0,
        description: Optional[str] = None,
        address: Optional[str] = None,
        image_url: Optional[str] = None,
        category_id: Optional[int] = None,
    ) -> POI:
        clean_name = name.strip()
        existing = self.get_by_name(clean_name)
        if existing:
            if (
                existing.latitude == 0.0
                and existing.longitude == 0.0
                and (latitude != 0.0 or longitude != 0.0)
            ):
                existing.latitude = latitude
                existing.longitude = longitude
            if existing.description is None and description is not None:
                existing.description = description
            if existing.address is None and address is not None:
                existing.address = address
            if existing.image_url is None and image_url is not None:
                existing.image_url = image_url
            if existing.category_id is None and category_id is not None:
                existing.category_id = category_id
            self.db.flush()
            return existing

        poi = POI(
            name=clean_name,
            latitude=latitude,
            longitude=longitude,
            description=description,
            address=address,
            image_url=image_url,
            category_id=category_id,
        )
        self.db.add(poi)
        self.db.flush()
        return poi

    def update(self, id: int, data: POIUpdate, category_id: Optional[int] = None) -> Optional[POI]:
        poi = self.get_by_id(id)
        if not poi:
            return None

        update_dict = data.model_dump(exclude_unset=True, exclude={"category_name"})
        if category_id is not None:
            update_dict["category_id"] = category_id

        for key, value in update_dict.items():
            setattr(poi, key, value)

        self.db.commit()
        return self.get_by_id(id)

    def delete(self, id: int) -> Optional[POI]:
        poi = self.get_by_id(id)
        if not poi:
            return None
        self.db.delete(poi)
        self.db.commit()
        return poi
