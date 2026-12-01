from sqlalchemy import inspect, text
from db.base import engine, Base
from db.models.route_point import RoutePoint
import db.models


def init_db():
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)

    if "route_points" in inspector.get_table_names():
        col_names = {c["name"] for c in inspector.get_columns("route_points")}
        if "poi_id" not in col_names:
            with engine.begin() as conn:
                legacy_rows = conn.execute(
                    text('SELECT route_id, name, latitude, longitude, "order" FROM route_points ORDER BY id')
                ).fetchall()

                RoutePoint.__table__.drop(bind=conn)
                RoutePoint.__table__.create(bind=conn)

                for route_id, name, lat, lng, order_val in legacy_rows:
                    clean_name = (name or "").strip()
                    if not clean_name:
                        continue

                    poi_row = conn.execute(
                        text("SELECT id FROM pois WHERE LOWER(name) = LOWER(:name) LIMIT 1"),
                        {"name": clean_name},
                    ).fetchone()

                    if poi_row:
                        poi_id = poi_row[0]
                    else:
                        poi_id = conn.execute(
                            text(
                                "INSERT INTO pois (name, latitude, longitude) "
                                "VALUES (:name, :lat, :lng) RETURNING id"
                            ),
                            {
                                "name": clean_name,
                                "lat": float(lat) if lat is not None else 0.0,
                                "lng": float(lng) if lng is not None else 0.0,
                            },
                        ).scalar_one()

                    route_exists = conn.execute(
                        text("SELECT id FROM routes WHERE id = :route_id"),
                        {"route_id": route_id},
                    ).fetchone()

                    if route_exists:
                        conn.execute(
                            text(
                                'INSERT INTO route_points (route_id, poi_id, "order") '
                                "VALUES (:route_id, :poi_id, :order_val)"
                            ),
                            {
                                "route_id": route_id,
                                "poi_id": poi_id,
                                "order_val": int(order_val) if order_val is not None else 0,
                            },
                        )


if __name__ == "__main__":
    init_db()
    print("✅ Tablas creadas y sincronizadas correctamente")
