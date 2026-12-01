from scripts.tests.client import ApiClient
from scripts.tests.reporter import TestReporter


def run_route_tests(client: ApiClient, reporter: TestReporter, creator_id: int):
    module = "Rutas & POIs"
    print(f"\n--- Ejecutando Pruebas de {module} ---")

    # 1. Crear ruta con paradas (reutilizando POIs reales de Tacna)
    route_payload = {
        "title": "Ruta de Prueba Automatizada",
        "start": "Mercado Central",
        "destination": "Plaza Zela",
        "description": "Ruta generada para validación de endpoints",
        "distance_km": 4.5,
        "duration_min": 25,
        "fare": 3.0,
        "category_name": "Turística",
        "stops": ["Mercado Central", "Av. Bolognesi", "Plaza Zela"],
    }

    status, created_route, latency = client.post(
        "/api/v1/routes/",
        data=route_payload,
        params={"creator_id": creator_id},
    )
    has_dual_props = (
        isinstance(created_route, dict)
        and "distanceKm" in created_route
        and "creatorName" in created_route
        and len(created_route.get("stops", [])) == 3
        and all("poi_id" in pt for pt in created_route.get("points", []))
    )
    success = status == 200 and has_dual_props
    reporter.log_result(
        module,
        "POST /api/v1/routes/",
        "POST",
        200,
        status,
        latency,
        success,
        "(Dual props frontend + poi_id OK)" if has_dual_props else "(Faltan props front/poi_id)",
    )

    route_id = created_route.get("id") if isinstance(created_route, dict) else None

    # 2. Listar rutas generales
    status, list_res, latency = client.get("/api/v1/routes/")
    success = status == 200 and isinstance(list_res, list) and len(list_res) > 0
    reporter.log_result(module, "GET /api/v1/routes/", "GET", 200, status, latency, success)

    # 3. Filtrar por búsqueda de texto
    status, search_res, latency = client.get("/api/v1/routes/", params={"search": "Zela"})
    success = status == 200 and any("Zela" in r.get("destination", "") for r in search_res)
    reporter.log_result(
        module, "GET /api/v1/routes/?search=Zela", "GET", 200, status, latency, success
    )

    # 4. Filtrar por categoría
    status, cat_res, latency = client.get("/api/v1/routes/", params={"category": "Turística"})
    success = status == 200 and all(r.get("category") == "Turística" for r in cat_res)
    reporter.log_result(
        module, "GET /api/v1/routes/?category=Turística", "GET", 200, status, latency, success
    )

    # 5. Filtrar por creador
    status, my_routes, latency = client.get("/api/v1/routes/", params={"creator_id": creator_id})
    success = status == 200 and all(r.get("creator_id") == creator_id for r in my_routes)
    reporter.log_result(
        module, f"GET /api/v1/routes/?creator_id={creator_id}", "GET", 200, status, latency, success
    )

    if route_id:
        # 6. Obtener detalle de ruta por ID
        status, detail_res, latency = client.get(f"/api/v1/routes/{route_id}")
        success = (
            status == 200
            and detail_res.get("id") == route_id
            and len(detail_res.get("points", [])) == 3
        )
        reporter.log_result(
            module, f"GET /api/v1/routes/{route_id}", "GET", 200, status, latency, success
        )

        # 7. Actualizar ruta
        up_payload = {"title": "Ruta de Prueba - Título Actualizado", "fare": 3.5}
        status, up_res, latency = client.put(
            f"/api/v1/routes/{route_id}", data=up_payload, params={"user_id": creator_id}
        )
        success = status == 200 and up_res.get("title") == up_payload["title"]
        reporter.log_result(
            module, f"PUT /api/v1/routes/{route_id}", "PUT", 200, status, latency, success
        )

    # 8. Pruebas específicas: Tabla intermedia con orden + supervivencia de POIs independientes
    poi_specs = [
        {"name": "POI Norte", "description": "Punto norte de prueba", "latitude": -17.99, "longitude": -70.25},
        {"name": "POI Centro", "description": "Punto centro de prueba", "latitude": -18.01, "longitude": -70.25},
        {"name": "POI Sur", "description": "Punto sur de prueba", "latitude": -18.03, "longitude": -70.25},
    ]
    created_pois = {}
    all_pois_created = True
    for spec in poi_specs:
        st, p_res, _ = client.post("/api/v1/pois/", data=spec)
        if st == 200 and isinstance(p_res, dict) and p_res.get("id"):
            created_pois[spec["name"]] = p_res["id"]
        else:
            all_pois_created = False

    if all_pois_created and len(created_pois) == 3:
        id_norte = created_pois["POI Norte"]
        id_centro = created_pois["POI Centro"]
        id_sur = created_pois["POI Sur"]

        # Crear ruta enlazando POIs en orden inverso: Sur [0] -> Centro [1] -> Norte [2]
        ordered_route_payload = {
            "title": "Ruta POI Ordenada",
            "description": "Validación de orden en tabla intermedia route_points",
            "distance_km": 5.2,
            "duration_min": 20,
            "fare": 2.5,
            "category_name": "Turística",
            "points": [
                {"poi_id": id_sur, "order": 0},
                {"poi_id": id_centro, "order": 1},
                {"poi_id": id_norte, "order": 2},
            ],
        }
        status, ordered_route, latency = client.post(
            "/api/v1/routes/",
            data=ordered_route_payload,
            params={"creator_id": creator_id},
        )
        ordered_route_id = ordered_route.get("id") if isinstance(ordered_route, dict) else None
        initial_points = ordered_route.get("points", []) if isinstance(ordered_route, dict) else []
        expected_initial_ids = [id_sur, id_centro, id_norte]
        success = (
            status == 200
            and [pt.get("poi_id") for pt in initial_points] == expected_initial_ids
            and [pt.get("order") for pt in initial_points] == [0, 1, 2]
        )
        reporter.log_result(
            module,
            "POST /api/v1/routes/ (con poi_id y orden)",
            "POST",
            200,
            status,
            latency,
            success,
        )

        if ordered_route_id:
            # Consultar GET /{id}/pois y GET /{id}
            status, route_pois, latency = client.get(f"/api/v1/routes/{ordered_route_id}/pois")
            success = (
                status == 200
                and isinstance(route_pois, list)
                and [pt.get("poi_id") for pt in route_pois] == expected_initial_ids
                and [pt.get("order") for pt in route_pois] == [0, 1, 2]
            )
            reporter.log_result(
                module,
                f"GET /api/v1/routes/{ordered_route_id}/pois",
                "GET",
                200,
                status,
                latency,
                success,
            )

            # Reordenar POIs en tabla intermedia: Norte [0] -> Centro [1] -> Sur [2]
            reordered_payload = [
                {"poi_id": id_norte, "order": 0},
                {"poi_id": id_centro, "order": 1},
                {"poi_id": id_sur, "order": 2},
            ]
            status, reordered_res, latency = client.put(
                f"/api/v1/routes/{ordered_route_id}/pois",
                data=reordered_payload,
                params={"user_id": creator_id},
            )
            expected_reordered_ids = [id_norte, id_centro, id_sur]
            success = (
                status == 200
                and isinstance(reordered_res, list)
                and [pt.get("poi_id") for pt in reordered_res] == expected_reordered_ids
                and [pt.get("order") for pt in reordered_res] == [0, 1, 2]
            )
            reporter.log_result(
                module,
                f"PUT /api/v1/routes/{ordered_route_id}/pois (reordenar)",
                "PUT",
                200,
                status,
                latency,
                success,
            )

            # Verificar que GET /api/v1/routes/{id} refleja el nuevo orden
            status, route_after, latency = client.get(f"/api/v1/routes/{ordered_route_id}")
            after_points = route_after.get("points", []) if isinstance(route_after, dict) else []
            success = (
                status == 200
                and [pt.get("poi_id") for pt in after_points] == expected_reordered_ids
                and [pt.get("order") for pt in after_points] == [0, 1, 2]
            )
            reporter.log_result(
                module,
                f"GET /api/v1/routes/{ordered_route_id} (orden actualizado)",
                "GET",
                200,
                status,
                latency,
                success,
            )

            # Eliminar la ruta ordenada y comprobar que los POIs NO desaparecen
            status, del_ord_res, latency = client.delete(
                f"/api/v1/routes/{ordered_route_id}", params={"user_id": creator_id}
            )
            success = status == 200 and isinstance(del_ord_res, dict) and del_ord_res.get("success") is True
            reporter.log_result(
                module,
                f"DELETE /api/v1/routes/{ordered_route_id} (sin borrar POIs)",
                "DELETE",
                200,
                status,
                latency,
                success,
            )

            # Verificar que los 3 POIs siguen existiendo independientemente
            surviving = True
            total_lat = 0.0
            for poi_id in [id_norte, id_centro, id_sur]:
                st_p, poi_check, lat_p = client.get(f"/api/v1/pois/{poi_id}")
                total_lat += lat_p
                if st_p != 200 or not isinstance(poi_check, dict) or poi_check.get("id") != poi_id:
                    surviving = False
            reporter.log_result(
                module,
                "CHECK POIs sobreviven al borrar ruta",
                "CHECK",
                200,
                200 if surviving else 404,
                total_lat / 3.0,
                surviving,
                "(3/3 POIs intactos)" if surviving else "(Algún POI desapareció)",
            )

        # Limpieza de los 3 POIs temporales
        for poi_id in [id_norte, id_centro, id_sur]:
            client.delete(f"/api/v1/pois/{poi_id}")

    return route_id
