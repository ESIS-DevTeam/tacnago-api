import time
from scripts.tests.client import ApiClient
from scripts.tests.reporter import TestReporter


def run_poi_tests(client: ApiClient, reporter: TestReporter):
    module = "POIs"
    print(f"\n--- Ejecutando Pruebas de {module} ---")

    # 1. Listar POIs existentes
    status, data, latency = client.get("/api/v1/pois/")
    success = status == 200 and isinstance(data, list)
    reporter.log_result(module, "GET /api/v1/pois/", "GET", 200, status, latency, success)

    # 2. Crear POI independiente en el mapa (sin ninguna ruta asociada)
    unique_tag = int(time.time())
    poi_payload = {
        "name": f"Mirador Intiorko Test {unique_tag}",
        "description": "Mirador panorámico independiente de prueba",
        "address": "Cerro Intiorko s/n, Tacna",
        "image_url": "https://example.com/intiorko.jpg",
        "latitude": -17.9712,
        "longitude": -70.2751,
        "category_name": "Turística",
    }
    status, created_poi, latency = client.post("/api/v1/pois/", data=poi_payload)
    has_fields = (
        isinstance(created_poi, dict)
        and created_poi.get("name") == poi_payload["name"]
        and created_poi.get("description") == poi_payload["description"]
        and created_poi.get("address") == poi_payload["address"]
        and created_poi.get("category") == "Turística"
    )
    success = status == 200 and has_fields
    reporter.log_result(
        module,
        "POST /api/v1/pois/ (independiente)",
        "POST",
        200,
        status,
        latency,
        success,
    )

    poi_id = created_poi.get("id") if isinstance(created_poi, dict) else None

    if poi_id:
        # 3. Obtener POI independiente por ID
        status, fetched_poi, latency = client.get(f"/api/v1/pois/{poi_id}")
        success = (
            status == 200
            and isinstance(fetched_poi, dict)
            and fetched_poi.get("id") == poi_id
            and fetched_poi.get("latitude") == poi_payload["latitude"]
            and fetched_poi.get("longitude") == poi_payload["longitude"]
        )
        reporter.log_result(module, f"GET /api/v1/pois/{poi_id}", "GET", 200, status, latency, success)

        # 4. Filtrar POIs por búsqueda de texto
        status, search_res, latency = client.get(
            "/api/v1/pois/", params={"search": f"Intiorko Test {unique_tag}"}
        )
        success = (
            status == 200
            and isinstance(search_res, list)
            and any(p.get("id") == poi_id for p in search_res)
        )
        reporter.log_result(
            module, "GET /api/v1/pois/?search=...", "GET", 200, status, latency, success
        )

        # 5. Filtrar POIs por categoría
        status, cat_res, latency = client.get("/api/v1/pois/", params={"category": "Turística"})
        success = (
            status == 200
            and isinstance(cat_res, list)
            and any(p.get("id") == poi_id for p in cat_res)
            and all(p.get("category") == "Turística" for p in cat_res)
        )
        reporter.log_result(
            module, "GET /api/v1/pois/?category=Turística", "GET", 200, status, latency, success
        )

        # 6. Actualizar información del POI
        update_payload = {
            "description": "Descripción actualizada del mirador independiente",
            "latitude": -17.9720,
            "longitude": -70.2760,
        }
        status, updated_poi, latency = client.put(f"/api/v1/pois/{poi_id}", data=update_payload)
        success = (
            status == 200
            and isinstance(updated_poi, dict)
            and updated_poi.get("description") == update_payload["description"]
            and updated_poi.get("latitude") == update_payload["latitude"]
        )
        reporter.log_result(module, f"PUT /api/v1/pois/{poi_id}", "PUT", 200, status, latency, success)

        # 7. Eliminar POI independiente
        status, del_res, latency = client.delete(f"/api/v1/pois/{poi_id}")
        success = status == 200 and isinstance(del_res, dict) and del_res.get("success") is True
        reporter.log_result(module, f"DELETE /api/v1/pois/{poi_id}", "DELETE", 200, status, latency, success)

        # 8. Verificar 404 tras eliminación
        status, _, latency = client.get(f"/api/v1/pois/{poi_id}")
        success = status == 404
        reporter.log_result(
            module, f"GET /api/v1/pois/{poi_id} (eliminado)", "GET", 404, status, latency, success
        )
