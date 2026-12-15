from core.config import settings
from pathlib import Path
from uuid import UUID, uuid4
from io import BytesIO
from fastapi import APIRouter, Depends, HTTPException, UploadFile, Request
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from repositories.integration import database, execute, rows, one, require
from services.identity import member
from services.publications import publication, publications, save_route, delete_route, lock_route
from schemas.integration import Publication

router=APIRouter()

@router.get("/categories")
def categories(actor=Depends(member),db=Depends(database)):
    return rows(db,"SELECT id,name FROM categories ORDER BY name")

@router.get("/pois")
def pois(actor=Depends(member),db=Depends(database)):
    return rows(db,"SELECT id,name,latitude AS lat,longitude AS lng FROM pois ORDER BY name,id")

@router.get("/routes")
def feed(search:str="",category:str="",duration:int|None=None,rating:float=0,actor=Depends(member),db=Depends(database)):
    return [r for r in publications(db,actor.id) if (not category or r["category"]==category)
            and (duration is None or r["duration_min"]<=duration) and (r["rating"] or 0)>=rating
            and all(word in " ".join(str(r[k] or "") for k in ("title","description","start","destination","creator_name","stops")).casefold() for word in search.casefold().split())]

@router.get("/me/routes")
def mine(actor=Depends(member),db=Depends(database)):
    return publications(db,actor.id,creator=actor.id)

@router.get("/users/{uid}/routes")
def by_author(uid:int,actor=Depends(member),db=Depends(database)):
    return publications(db,actor.id,creator=uid)

@router.get("/routes/{rid}")
def detail(rid:int,actor=Depends(member),db=Depends(database)):
    return publication(db,actor.id,rid)

@router.post("/routes",status_code=201)
def create(data:Publication,actor=Depends(member),db=Depends(database)):
    result=save_route(db,actor.id,data)
    db.commit()
    return result

@router.patch("/routes/{rid}")
def edit(rid:int,data:Publication,actor=Depends(member),db=Depends(database)):
    result=save_route(db,actor.id,data,rid)
    db.commit()
    return result

@router.delete("/routes/{rid}")
def remove(rid:int,actor=Depends(member),db=Depends(database)):
    lock_route(db,rid,actor.id)
    delete_route(db,rid)
    db.commit()
    return {"deleted":True}

def directory():
    configured=settings.TACNA_MEDIA_DIR
    if not configured: raise HTTPException(503,"Configura TACNA_MEDIA_DIR con un directorio persistente.")
    return Path(configured)

@router.post("/photos",status_code=201)
def upload(file:UploadFile,actor=Depends(member),db=Depends(database)):
    raw=file.file.read(5_000_001)
    if len(raw)>5_000_000: raise HTTPException(413,"La imagen supera 5 MB.")
    try:
        with Image.open(BytesIO(raw)) as img:
            if img.format not in ("JPEG","PNG","WEBP") or img.width*img.height>16_000_000:
                raise HTTPException(422,"Formato o dimensiones no permitidos.")
            image=ImageOps.exif_transpose(img).convert("RGB")
            image.thumbnail((1600,1600))
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError):
        raise HTTPException(422,"Imagen inválida.")
    folder=directory()
    folder.mkdir(parents=True,exist_ok=True)
    pid=uuid4()
    path=folder/(str(pid)+".jpg")
    try:
        image.save(path,"JPEG",quality=84)
        execute(db,"INSERT INTO tacna_private.photos(id,owner_id) VALUES(:pid,:uid)",pid=pid,uid=actor.id)
        db.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {"id":str(pid)}

@router.get("/photos/{pid}")
def photo(pid:UUID,db=Depends(database)):
    require(one(db,"""SELECT ph.id FROM tacna_private.photos ph JOIN tacna_private.publications p ON p.id=ph.route_id
        WHERE ph.id=:pid AND NOT p.hidden""",pid=pid))
    path=directory()/(str(pid)+".jpg")
    if not path.is_file(): raise HTTPException(404,"Fotografía no disponible.")
    return FileResponse(path,media_type="image/jpeg")
