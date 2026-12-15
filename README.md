# Tacna GO API

FastAPI publica el contrato de la SPA bajo `/api/v1`. SQLAlchemy y Psycopg 3 conectan PostgreSQL. La revisión integrada está probada con una copia local restaurada del esquema de Supabase. La base remota conserva el esquema anterior.

## Ejecutar la demostración integrada en este equipo

Desde la raíz del backend en PowerShell, con el clúster de QA ya iniciado:

```powershell
$py = Join-Path $env:LOCALAPPDATA 'TacnaGO\venv\Scripts\python.exe'
& $py -B -m scripts.serve_copy
```

La API queda en [localhost:8000](http://localhost:8000) y el contrato interactivo en [Swagger UI](http://localhost:8000/docs). El lanzador carga la conexión privada de la copia y verifica host, puerto y nombre de la base. Permite los orígenes de Vite de localhost y 127.0.0.1 en el puerto 5173. Abrir un segundo terminal en el frontend y ejecutar `npm run dev`.

Para iniciar la copia después de apagar el equipo, desde PowerShell:

```powershell
$qa = Join-Path $env:LOCALAPPDATA 'TacnaGO\qa-20261210'
pg_isready -h 127.0.0.1 -p 55483
# Si está detenida
pg_ctl -D "$qa\cluster" -l "$qa\postgres.log" -o "-p 55483 -h 127.0.0.1" -w start
```

Registrar usuarios normales en la web. Para crear un **administrador nuevo de QA**, ejecutar `& $py -B -m scripts.create_qa_admin` desde esta carpeta. Solicita una contraseña sin eco, genera el hash y rechaza correos existentes. Las cuentas del mock pertenecen solo al simulador.

## Dependencias y despliegue

En un entorno Python independiente, instalar `python -m pip install -r requirements.txt`. Para probar, usar `requirements-dev.txt`. El proceso habitual es `python -m uvicorn main:app --host 127.0.0.1 --port 8000` desde la raíz, **solo sobre una base que ya tenga la revisión 001_integracion**. Para este ensayo utilizar el lanzador de copia anterior. El archivo privado `.env` contiene la conexión del backend. Configurar también `CORS_ORIGINS` y `TACNA_MEDIA_DIR` con los orígenes permitidos y el directorio persistente de imágenes. La API no ejecuta migraciones al arrancar.

La configuración inspeccionada aporta PostgreSQL de Supabase. No se encontraron parámetros de bucket o credenciales de Storage en la configuración del proyecto. Las fotos de QA residen en el directorio privado de la copia y se sirven mediante FastAPI. Para un despliegue en Render se requiere un volumen persistente respaldado o una integración con almacenamiento de objetos. Respaldar también los archivos al respaldar la base. Las subidas abandonadas y archivos de publicaciones borradas requieren una política de purga de disco.

## Modelo y migración

La revisión Alembic parte de las once tablas originales en `public`. Conserva los ID, los datos y las coordenadas numéricas. Añade las restricciones de votos y seguimientos, fecha de reseña y actor/tipo de notificación. El esquema `tacna_private` contiene perfiles extendidos y roles, sesiones, metadatos de fotos, visibilidad de rutas, colecciones y miembros, reportes, incidencias, auditoría administrativa y una vista de lectura de publicaciones. El promedio se recalcula dentro de la transacción de reseñas. La creación de rutas, puntos y asociaciones fotográficas se confirma conjuntamente.

La copia de QA ya está migrada. El inicializador histórico `database.py` puede reconstruir estructuras antiguas y el seed contiene escrituras. Ambos están fuera del procedimiento de integración. Para revisar el estado de Alembic usar el entorno privado de la copia. La reversión con datos de las nuevas funciones requiere restaurar un respaldo en una instancia separada. El comando downgrade se detiene para evitar perder esa información. Antes de una migración remota hacen falta aprobación y un respaldo actualizado verificable.

El registro almacena verificadores scrypt. Las sesiones usan Bearer opaco, con huella en PostgreSQL, revocación en logout y vencimiento a las 12 horas. La cuenta histórica requiere una transición de credenciales acordada si conserva el formato antiguo. La nueva API no comprueba contraseñas en texto plano. La identidad proviene de la sesión y el servidor verifica rol, estado y propiedad. Los routers históricos permanecen en el repositorio. La aplicación monta los routers de la versión integrada y su contrato autenticado.

## Pruebas

Con la copia local iniciada, desde esta carpeta:

```powershell
$qa = Join-Path $env:LOCALAPPDATA 'TacnaGO\qa-20261210'
$py = Join-Path $env:LOCALAPPDATA 'TacnaGO\venv\Scripts\python.exe'
$env:DATABASE_URL = ([IO.File]::ReadAllText("$qa\qa.env").Trim() -split '=',2)[1]
$env:TACNA_MEDIA_DIR = "$qa\photos"
& $py -B -m pytest -q -p no:cacheprovider
Remove-Item Env:DATABASE_URL,Env:TACNA_MEDIA_DIR
```

La suite de integración comprueba el destino antes de escribir y utiliza cuentas nuevas por ejecución. Las pruebas de Chrome están en el frontend. [Referencia REST](docs/ENDPOINTS.md).

## Presentación universitaria local

Ejecuta `python -B -m scripts.serve_presentacion` con el entorno Python de Tacna GO para iniciar FastAPI en 127.0.0.1:8000. El lanzador exige PostgreSQL local en 55483 y la marca de presentación. El catálogo ya está instalado. Para un ensayo de lectura con Chrome y sesiones revertidas, ejecuta `python -B -m scripts.verificar_presentacion`. El seed `scripts.seed_presentacion` comprueba su marca antes de insertar. Consulta el [manual de cuentas, pgAdmin y fotografía](../tacna-go/docs/PRESENTACION.md).
