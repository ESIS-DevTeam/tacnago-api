from database import init_db
from db.base import SessionLocal
from db.models.category import Category
from db.models.poi import POI
from db.models.user import User
from db.models.route import Route
from db.models.route_point import RoutePoint
from db.models.route_like import RouteLike
from db.models.route_save import RouteSave
import db.models


def seed_data():
    init_db()
    db = SessionLocal()
    try:
        # 1. Sembrar categorías iniciales
        default_categories = [
            ("Transporte", "Rutas de movilidad urbana y transporte público"),
            ("Turística", "Circuitos turísticos y patrimonio cultural de Tacna"),
            ("Gastronómica", "Recorridos por zonas gastronómicas y restaurantes"),
            ("Comercial", "Circuitos de compras, mercadillos y centros comerciales"),
            ("Deportiva", "Rutas para running, ciclismo y deportes al aire libre"),
            ("General", "Rutas generales"),
        ]
        category_map = {}
        for name, desc in default_categories:
            cat = db.query(Category).filter_by(name=name).first()
            if not cat:
                cat = Category(name=name, description=desc)
                db.add(cat)
                db.flush()
            category_map[name] = cat
        db.commit()

        # 2. Sembrar POIs independientes en el mapa de Tacna
        default_pois = [
            (
                "Mercado Central",
                -18.0117,
                -70.2505,
                "Comercial",
                "Principal centro de abastos y gastronomía tradicional de Tacna",
                "Av. Coronel Bolognesi cuadra 8",
            ),
            (
                "Av. Bolognesi",
                -18.0128,
                -70.2508,
                "Turística",
                "Alameda histórica principal bordeada de palmeras en el centro de Tacna",
                "Av. Coronel Bolognesi",
            ),
            (
                "Paseo Cívico",
                -18.0138,
                -70.2510,
                "Turística",
                "Plaza principal donde se ubican el Arco Parabólico, la Catedral y la Pileta Ornamental",
                "Centro Cívico de Tacna",
            ),
            (
                "Plaza Zela",
                -18.0102,
                -70.2478,
                "Turística",
                "Plaza histórica en homenaje al prócer Francisco Antonio de Zela",
                "Calle Zela con Patricio Meléndez",
            ),
            (
                "Alto de la Alianza",
                -17.9694,
                -70.2764,
                "Turística",
                "Complejo Monumental y Museo de Sitio del Campo de la Alianza",
                "Cerro Intiorko, Alto de la Alianza",
            ),
            (
                "Terminal Terrestre",
                -18.0039,
                -70.2606,
                "Transporte",
                "Terminal Terrestre Nacional e Internacional Manuel A. Odría",
                "Calle Hipólito Unanue s/n",
            ),
            (
                "Museo Ferroviario",
                -18.0110,
                -70.2536,
                "Turística",
                "Museo Ferroviario Nacional de Tacna en la histórica estación Tacna-Arica",
                "Av. 2 de Mayo con Calle Gregorio Albarracín",
            ),
        ]

        poi_map = {}
        for name, lat, lng, cat_name, desc, address in default_pois:
            cat = category_map.get(cat_name)
            cat_id = cat.id if cat else None
            poi = db.query(POI).filter(POI.name.ilike(name)).first()
            if not poi:
                poi = POI(
                    name=name,
                    latitude=lat,
                    longitude=lng,
                    description=desc,
                    address=address,
                    category_id=cat_id,
                )
                db.add(poi)
                db.flush()
            else:
                if poi.latitude == 0.0 and poi.longitude == 0.0:
                    poi.latitude = lat
                    poi.longitude = lng
                if not poi.description:
                    poi.description = desc
                if not poi.address:
                    poi.address = address
                if poi.category_id is None and cat_id is not None:
                    poi.category_id = cat_id
                db.flush()
            poi_map[name] = poi
        db.commit()

        # 3. Sembrar usuario de prueba
        demo_user = db.query(User).filter_by(email="demo@tacnago.pe").first()
        if not demo_user:
            demo_user = User(
                name="Aramis Claros",
                email="demo@tacnago.pe",
                password="123456",
                avatar="",
                bio="Descubriendo Tacna, una ruta a la vez.",
            )
            db.add(demo_user)
            db.commit()
            db.refresh(demo_user)

        # 4. Sembrar rutas de ejemplo enlazadas mediante la tabla intermedia route_points
        cat_comercial = category_map.get("Comercial")
        route_1 = (
            db.query(Route)
            .filter_by(title="Ruta 1 - Centro", creator_id=demo_user.id)
            .first()
        )
        if not route_1:
            route_1 = Route(
                title="Ruta 1 - Centro",
                start="Mercado Central",
                destination="Paseo Cívico",
                description="Del Mercado Central al Paseo Cívico, por Av. Bolognesi.",
                fare=2.0,
                distance_km=2.4,
                duration_min=12,
                rating=5.0,
                category_id=cat_comercial.id if cat_comercial else 1,
                creator_id=demo_user.id,
            )
            db.add(route_1)
            db.commit()
            db.refresh(route_1)

        if db.query(RoutePoint).filter_by(route_id=route_1.id).count() == 0:
            for idx, stop_name in enumerate(["Mercado Central", "Av. Bolognesi", "Paseo Cívico"]):
                db.add(
                    RoutePoint(
                        route_id=route_1.id,
                        poi_id=poi_map[stop_name].id,
                        order=idx,
                    )
                )
            db.commit()

        cat_turistica = category_map.get("Turística")
        route_2 = (
            db.query(Route)
            .filter_by(title="Circuito Histórico", creator_id=demo_user.id)
            .first()
        )
        if not route_2:
            route_2 = Route(
                title="Circuito Histórico",
                start="Alto de la Alianza",
                destination="Plaza Zela",
                description="Recorrido histórico compartiendo Av. Bolognesi y Paseo Cívico.",
                fare=2.5,
                distance_km=6.8,
                duration_min=24,
                rating=4.8,
                category_id=cat_turistica.id if cat_turistica else 1,
                creator_id=demo_user.id,
            )
            db.add(route_2)
            db.commit()
            db.refresh(route_2)

        if db.query(RoutePoint).filter_by(route_id=route_2.id).count() == 0:
            for idx, stop_name in enumerate(
                ["Alto de la Alianza", "Av. Bolognesi", "Paseo Cívico", "Plaza Zela"]
            ):
                db.add(
                    RoutePoint(
                        route_id=route_2.id,
                        poi_id=poi_map[stop_name].id,
                        order=idx,
                    )
                )
            db.commit()

        # 5. Agregar likes y rutas guardadas de ejemplo sin duplicar registros
        likes_added = 0
        saves_added = 0
        for route in (route_1, route_2):
            existing_like = (
                db.query(RouteLike)
                .filter_by(user_id=demo_user.id, route_id=route.id)
                .first()
            )
            if not existing_like:
                db.add(RouteLike(user_id=demo_user.id, route_id=route.id))
                likes_added += 1

            existing_save = (
                db.query(RouteSave)
                .filter_by(user_id=demo_user.id, route_id=route.id)
                .first()
            )
            if not existing_save:
                db.add(RouteSave(user_id=demo_user.id, route_id=route.id))
                saves_added += 1
        db.commit()

        print(
            "✅ Datos semilla cargados con éxito "
            f"(likes nuevos: {likes_added}, rutas guardadas nuevas: {saves_added})"
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed_data()
