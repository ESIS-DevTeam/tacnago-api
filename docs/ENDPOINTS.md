# Contrato REST integrado

Base `/api/v1`. Swagger en `/docs` describe los cuerpos de entrada. Las respuestas del dominio emplean snake_case. El adaptador de React traduce las claves a camelCase y normaliza los identificadores. Los endpoints de datos usan Bearer. Los perfiles públicos omiten email ajeno. Las listas devuelven arrays JSON.

| Pantalla | Métodos y recursos | Datos o efecto |
|---|---|---|
| Sesión | POST /auth/register, POST /auth/login, GET /me, POST /auth/logout | Registro con name, email, password. Login con email y password. Ambos retornan access_token y user. GET recupera la identidad. Logout revoca la sesión. |
| Perfil y comunidad | PATCH /me, GET /me/community, GET /users/{id} | Perfil, estadísticas, avatar, preferencias y búsqueda con search. |
| Seguimiento | PUT y DELETE /me/following/{id}, GET /users/{id}/followers y /following | Operación por sesión y listas de ID. |
| Inicio y mapa | GET /categories, /pois, /routes, /routes/{id}, /me/routes, /users/{id}/routes | Rutas con autor, puntos, geometría, métricas, IDs de fotos ordenados y estado social. GET /routes admite search, category, duration y rating. |
| Publicar | POST /photos, POST /routes, PATCH y DELETE /routes/{id} | Primero multipart con campo file. La publicación envía title, description, category, waypoints y photos (hasta cuatro UUID propios). GET /photos/{id} entrega JPEG solo si está asociado a una publicación visible. |
| Reseñas | GET /routes/{id}/reviews, PUT y DELETE /routes/{id}/reviews/me | rating entero 1–5 y comment. Una reseña por usuario y ruta. |
| Reacciones | PUT /routes/{id}/like, PUT /me/favorites/{id}, GET /me/library | liked o saved. La respuesta confirma la reacción o la biblioteca actualizada. |
| Colecciones | POST /me/collections, PUT y DELETE /me/collections/{id}, GET /users/{id}/collections | name, visibility y routeIds. La consulta pública muestra solo colecciones públicas y rutas visibles. |
| Recorridas | POST y GET /me/history | POST recibe routeId. GET devuelve recorridas del usuario por fecha, con ruta embebida. |
| Notificaciones | GET y PATCH /me/notifications, PATCH /me/notifications/{id} | Lectura de todas o individual. Seguir, publicar para seguidores, valorar y dar like generan eventos. |
| Moderación | POST /reviews/{id}/reports, POST /incidents | Reporte con reason. Incidencia con routeId y description. |
| Administración | GET /admin/overview, POST /admin/{group}/{id}/actions | Usuarios, publicaciones, reportes, incidencias y estadísticas. Acciones verificadas por grupo y registradas en moderation_log. |

Errores previstos: 401 para credenciales o sesión inválida, 403 para rol o propietario incorrecto, 404 para recurso inaccesible, 409 para correo duplicado, 413 para archivo grande y 422 para validación. Las transacciones fallidas se revierten al cerrar la sesión de base de datos.
