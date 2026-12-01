from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy import or_
from typing import Optional, List
from db.models.route import Route
from db.models.route_point import RoutePoint
from db.models.poi import POI
from db.models.category import Category
from repositories.poi_repo import POIRepository
from schemas.route import RouteCreate, RouteUpdate, RoutePointCreate


class RouteRepository:
    def __init__(self, db: Session):
        self.db = db
        self.poi_repo = POIRepository(db)

    def _attach_points(
        self,
        route: Route,
        points: Optional[List[RoutePointCreate]] = None,
        poi_ids: Optional[List[int]] = None,
        stops: Optional[List[str]] = None,
        overwrite_endpoints: bool = False,
    ):
        recorded: List[tuple[int, POI]] = []

        if points is not None:
            for idx, pt in enumerate(points):
                order_val = pt.order if pt.order is not None else idx
                if pt.poi_id is not None:
                    poi = self.poi_repo.get_by_id(pt.poi_id)
                    if not poi:
                        raise ValueError(f"No existe el POI con id {pt.poi_id}")
                elif pt.name and pt.name.strip():
                    poi = self.poi_repo.get_or_create_by_name(
                        name=pt.name,
                        latitude=pt.latitude if pt.latitude is not None else 0.0,
                        longitude=pt.longitude if pt.longitude is not None else 0.0,
                        description=pt.description,
                        address=pt.address,
                        image_url=pt.image_url,
                    )
                else:
                    raise ValueError("Cada punto debe especificar 'poi_id' o 'name'.")

                self.db.add(RoutePoint(route_id=route.id, poi_id=poi.id, order=order_val))
                recorded.append((order_val, poi))
        elif poi_ids is not None:
            for idx, pid in enumerate(poi_ids):
                poi = self.poi_repo.get_by_id(pid)
                if not poi:
                    raise ValueError(f"No existe el POI con id {pid}")
                self.db.add(RoutePoint(route_id=route.id, poi_id=poi.id, order=idx))
                recorded.append((idx, poi))
        elif stops is not None:
            for idx, stop_name in enumerate(stops):
                if not stop_name or not stop_name.strip():
                    continue
                poi = self.poi_repo.get_or_create_by_name(name=stop_name)
                self.db.add(RoutePoint(route_id=route.id, poi_id=poi.id, order=idx))
                recorded.append((idx, poi))

        if recorded:
            recorded.sort(key=lambda item: item[0])
            if overwrite_endpoints or not route.start:
                route.start = recorded[0][1].name
            if overwrite_endpoints or not route.destination:
                route.destination = recorded[-1][1].name

    def create(self, data: RouteCreate, creator_id: int, category_id: int) -> Route:
        try:
            route = Route(
                title=data.title,
                start=data.start,
                destination=data.destination,
                description=data.description,
                distance_km=data.distance_km,
                duration_min=data.duration_min,
                fare=data.fare if data.fare is not None else 0.0,
                rating=0.0,
                category_id=category_id,
                creator_id=creator_id,
            )
            self.db.add(route)
            self.db.flush()

            points = data.points if data.points else None
            poi_ids = data.poi_ids if (not points and data.poi_ids) else None
            stops = data.stops if (not points and not poi_ids and data.stops) else None

            self._attach_points(route, points=points, poi_ids=poi_ids, stops=stops)

            self.db.commit()
            self.db.expire_all()
            return self.get_by_id(route.id)
        except ValueError:
            self.db.rollback()
            raise

    def get_all(
        self,
        search: Optional[str] = None,
        category: Optional[str] = None,
        creator_id: Optional[int] = None,
        paginate: bool = False,
        page: int = 1,
        page_size: int = 10,
    ):
        query = self.db.query(Route).options(
            joinedload(Route.category),
            joinedload(Route.creator),
            selectinload(Route.points).joinedload(RoutePoint.poi).joinedload(POI.category),
        )

        if creator_id is not None:
            query = query.filter(Route.creator_id == creator_id)

        if category and category.lower() != "todas":
            query = query.join(Route.category).filter(Category.name.ilike(category))

        if search:
            s = f"%{search}%"
            query = query.filter(
                or_(
                    Route.title.ilike(s),
                    Route.start.ilike(s),
                    Route.destination.ilike(s),
                    Route.description.ilike(s),
                    Route.points.any(RoutePoint.poi.has(POI.name.ilike(s))),
                )
            )

        query = query.order_by(Route.created_at.desc())

        if not paginate:
            return query.all()

        total = query.count()
        offset = (page - 1) * page_size
        items = query.offset(offset).limit(page_size).all()
        return items, total

    def get_by_id(self, id: int) -> Optional[Route]:
        return (
            self.db.query(Route)
            .options(
                joinedload(Route.category),
                joinedload(Route.creator),
                selectinload(Route.points).joinedload(RoutePoint.poi).joinedload(POI.category),
            )
            .filter(Route.id == id)
            .first()
        )

    def update(self, id: int, data: RouteUpdate, category_id: Optional[int] = None) -> Optional[Route]:
        route = self.get_by_id(id)
        if not route:
            return None

        try:
            update_dict = data.model_dump(
                exclude_unset=True,
                exclude={"stops", "points", "poi_ids", "category_name"},
            )
            if category_id is not None:
                update_dict["category_id"] = category_id

            for key, value in update_dict.items():
                setattr(route, key, value)

            if data.points is not None or data.poi_ids is not None or data.stops is not None:
                self.db.query(RoutePoint).filter(RoutePoint.route_id == route.id).delete(
                    synchronize_session=False
                )
                self.db.flush()

                if data.points is not None:
                    self._attach_points(route, points=data.points)
                elif data.poi_ids is not None:
                    self._attach_points(route, poi_ids=data.poi_ids)
                elif data.stops is not None:
                    self._attach_points(route, stops=data.stops)

            self.db.commit()
            self.db.expire_all()
            return self.get_by_id(route.id)
        except ValueError:
            self.db.rollback()
            raise

    def replace_route_points(self, route_id: int, points: List[RoutePointCreate]) -> Optional[Route]:
        route = self.get_by_id(route_id)
        if not route:
            return None

        try:
            self.db.query(RoutePoint).filter(RoutePoint.route_id == route.id).delete(
                synchronize_session=False
            )
            self.db.flush()
            self._attach_points(route, points=points, overwrite_endpoints=True)
            self.db.commit()
            self.db.expire_all()
            return self.get_by_id(route.id)
        except ValueError:
            self.db.rollback()
            raise

    def delete(self, id: int) -> Optional[Route]:
        route = self.get_by_id(id)
        if not route:
            return None
        self.db.delete(route)
        self.db.commit()
        return route
