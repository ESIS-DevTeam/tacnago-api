from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from core.config import settings
from api.v1.routes import accounts, publications, interactions, administration

app = FastAPI(title="Tacna GO", version="2.0")
app.add_middleware(CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.CORS_ORIGINS.split(",") if origin.strip()],
    allow_methods=["GET","POST","PUT","PATCH","DELETE","OPTIONS"],
    allow_headers=["Authorization","Content-Type"])
for router in (accounts.router,publications.router,interactions.router,administration.router):
    app.include_router(router,prefix="/api/v1")

@app.exception_handler(RequestValidationError)
async def invalid_request(request, error):
    return JSONResponse(status_code=422,content={"detail":[{"loc":e["loc"],"msg":e["msg"]} for e in error.errors()]})

@app.get("/")
def health():
    return {"message":"Tacna GO API"}
