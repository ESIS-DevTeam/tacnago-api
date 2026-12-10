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
            (
                "Catedral de Tacna",
                -18.0135,
                -70.2510,
                "Turística",
                "Basílica neorrenacentista ubicada frente al Paseo Cívico de Tacna",
                "Paseo Cívico de Tacna",
            ),
            (
                "Arco Parabólico",
                -18.0133,
                -70.2512,
                "Turística",
                "Monumento dedicado a los héroes Francisco Bolognesi y Miguel Grau",
                "Paseo Cívico de Tacna",
            ),
            (
                "Pileta Ornamental",
                -18.0138,
                -70.2511,
                "Turística",
                "Fuente ornamental de hierro ubicada en el centro del Paseo Cívico",
                "Paseo Cívico de Tacna",
            ),
            (
                "Casa Zela",
                -18.0111,
                -70.2484,
                "Turística",
                "Casa histórica vinculada al prócer Francisco Antonio de Zela",
                "Calle Zela",
            ),
            (
                "Teatro Municipal",
                -18.0124,
                -70.2493,
                "Turística",
                "Teatro histórico del centro de Tacna",
                "Calle 2 de Mayo",
            ),
            (
                "Mercado Grau",
                -18.0147,
                -70.2550,
                "Comercial",
                "Mercado tradicional con puestos de abastos y productos locales",
                "Av. Coronel Mendoza",
            ),
            (
                "Parque de la Locomotora",
                -18.0113,
                -70.2560,
                "Turística",
                "Espacio público que conserva una locomotora histórica de Tacna",
                "Av. Grau",
            ),
            (
                "Estadio Jorge Basadre",
                -18.0167,
                -70.2489,
                "Deportiva",
                "Principal recinto deportivo de la ciudad de Tacna",
                "Av. Augusto B. Leguía",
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
        default_routes = [
            (
                "Ruta 1 - Centro",
                "Del Mercado Central al Paseo Cívico, por Av. Bolognesi.",
                2.0,
                2.4,
                12,
                "Comercial",
                ["Mercado Central", "Av. Bolognesi", "Paseo Cívico"],
                5.0,
            ),
            (
                "Circuito Histórico",
                "Recorrido histórico compartiendo Av. Bolognesi y Paseo Cívico.",
                2.5,
                6.8,
                24,
                "Turística",
                ["Alto de la Alianza", "Av. Bolognesi", "Paseo Cívico", "Plaza Zela"],
                4.8,
            ),
            (
                "Ruta Cultural del Centro",
                "Visita los principales monumentos y espacios culturales del centro de Tacna.",
                0.0,
                2.6,
                35,
                "Turística",
                [
                    "Casa Zela",
                    "Teatro Municipal",
                    "Catedral de Tacna",
                    "Arco Parabólico",
                    "Museo Ferroviario",
                ],
                4.9,
            ),
            (
                "Ruta de Mercados",
                "Recorrido por mercados tradicionales y el eje comercial de la ciudad.",
                1.5,
                3.1,
                18,
                "Comercial",
                ["Mercado Central", "Mercado Grau", "Av. Bolognesi", "Paseo Cívico"],
                4.6,
            ),
            (
                "Paseo de la Locomotora al Centro",
                "Conecta el parque de la locomotora con los atractivos del centro histórico.",
                1.5,
                2.8,
                16,
                "Turística",
                ["Parque de la Locomotora", "Museo Ferroviario", "Av. Bolognesi", "Paseo Cívico"],
                4.7,
            ),
            (
                "Ruta Deportiva Jorge Basadre",
                "Recorrido urbano para llegar al principal recinto deportivo de Tacna.",
                1.5,
                3.5,
                20,
                "Deportiva",
                ["Paseo Cívico", "Av. Bolognesi", "Estadio Jorge Basadre"],
                4.5,
            ),
        ]

        demo_routes = []
        for (
            title,
            description,
            fare,
            distance,
            duration,
            cat_name,
            stops,
            rating,
        ) in default_routes:
            route = (
                db.query(Route)
                .filter_by(title=title, creator_id=demo_user.id)
                .first()
            )
            category = category_map[cat_name]
            if not route:
                route = Route(
                    title=title,
                    start=stops[0],
                    destination=stops[-1],
                    description=description,
                    fare=fare,
                    distance_km=distance,
                    duration_min=duration,
                    rating=rating,
                    category_id=category.id,
                    creator_id=demo_user.id,
                )
                db.add(route)
                db.flush()

            if db.query(RoutePoint).filter_by(route_id=route.id).count() == 0:
                for idx, stop_name in enumerate(stops):
                    db.add(
                        RoutePoint(
                            route_id=route.id,
                            poi_id=poi_map[stop_name].id,
                            order=idx,
                        )
                    )
            demo_routes.append(route)
        db.commit()

        # 5. Agregar likes y rutas guardadas de ejemplo sin duplicar registros
        likes_added = 0
        saves_added = 0
        for route in demo_routes:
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
