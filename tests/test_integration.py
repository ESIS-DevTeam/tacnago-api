"""QA contra la copia local restaurada. Ninguna prueba puede apuntar a Supabase."""
import os
import secrets
from uuid import uuid4
import pytest
from sqlalchemy.engine import make_url

@pytest.fixture
def api():
    url=make_url(os.environ.get("DATABASE_URL","sqlite://"))
    if (url.host,url.port,url.database)!=("127.0.0.1",55483,"postgres"):
        pytest.skip("Se necesita la copia PostgreSQL local en el puerto de QA.")
    from fastapi.testclient import TestClient
    from main import app
    from db.base import engine
    from sqlalchemy import text
    with engine.connect() as connection:
        if connection.scalar(text("select to_regclass('tacna_private.presentacion_seed') is not null")):
            pytest.skip("PRESENTACION protegida. Utiliza pruebas con rollback.")
    with TestClient(app) as client:
        yield client

def test_full_journey(api):
    from db.base import engine
    from sqlalchemy import text
    from io import BytesIO
    from PIL import Image
    prefix="QA-"+uuid4().hex[:12]
    password=secrets.token_urlsafe(24)
    def call(method,path,status=200,headers=None,**options):
        r=api.request(method,"/api/v1"+path,headers=headers or {},**options)
        assert r.status_code==status, (method,path,r.status_code)
        return r.json()
    def create_account(label):
        data=dict(name=prefix+label,email=prefix+label+"@example.test",password=password)
        result=call("POST","/auth/register",201,json=data)
        return result["user"]["id"],{"Authorization":"Bearer "+result["access_token"]},data
    a,author,credentials=create_account("autor")
    b,visitor,_=create_account("visitante")
    m,moderator,_=create_account("moderador")
    with engine.begin() as c:
        c.execute(text("INSERT INTO tacna_private.profiles(user_id,role) SELECT id,'admin' FROM users WHERE id=:id AND email=:email"),
                  {"id":m,"email":(prefix+"moderador@example.test").lower()})
    login=call("POST","/auth/login",json={k:credentials[k] for k in ("email","password")})
    assert call("GET","/me",headers={"Authorization":"Bearer "+login["access_token"]})["id"]==a
    call("GET","/admin/overview",403,author)
    call("GET","/me",401)
    assert len(call("GET","/routes",headers=author))>=7
    category=call("GET","/categories",headers=author)[0]["name"]
    call("PUT",f"/me/following/{a}",headers=visitor)
    call("PUT",f"/me/following/{a}",headers=visitor)
    assert call("GET",f"/users/{a}/followers",headers=visitor).count(b)==1
    assert call("GET",f"/users/{a}",headers=visitor)["name"]==prefix+"autor"
    image=BytesIO()
    Image.new("RGB",(16,16),"red").save(image,"JPEG")
    photo=call("POST","/photos",201,author,files={"file":("qa.jpg",image.getvalue(),"image/jpeg")})["id"]
    data={"title":prefix,"description":"Recorrido QA","category":category,"photos":[photo],
          "waypoints":[{"name":prefix+" A","lat":-18.01,"lng":-70.25},{"name":prefix+" B","lat":-18.02,"lng":-70.24}]}
    route=call("POST","/routes",201,author,json=data)
    rid=route["id"]
    assert api.get("/api/v1/photos/"+photo).status_code==200
    with engine.connect() as c:
        assert c.scalar(text("SELECT creator_id FROM routes WHERE id=:id AND title=:title"),{"id":rid,"title":prefix})==a
    assert call("GET",f"/routes/{rid}",headers=visitor)["geometry"]["coordinates"][0]==[-70.25,-18.01]
    call("PATCH",f"/routes/{rid}",403,visitor,json=data)
    data["title"]+=" editada"
    call("PATCH",f"/routes/{rid}",headers=author,json=data)
    for state in (True,False,True):
        assert call("PUT",f"/routes/{rid}/like",headers=visitor,json={"liked":state})["liked"]==state
        lib=call("PUT",f"/me/favorites/{rid}",headers=visitor,json={"saved":state})
        assert (rid in lib["favorites"])==state
    lib=call("POST","/me/collections",headers=visitor,json={"name":prefix,"routeIds":[rid],"visibility":"public"})
    cid=lib["collections"][0]["id"]
    assert call("GET",f"/users/{b}/collections",headers=author)[0]["routes"][0]["id"]==rid
    call("DELETE",f"/me/collections/{cid}",404,author)
    call("DELETE",f"/me/collections/{cid}",headers=visitor)
    for rating in (4,5):
        vote=call("PUT",f"/routes/{rid}/reviews/me",headers=visitor,json={"rating":rating,"comment":"Opinión QA"})
    assert len(call("GET",f"/routes/{rid}/reviews",headers=visitor))==1
    assert call("GET",f"/routes/{rid}",headers=visitor)["rating"]==5
    call("POST",f"/reviews/{vote['id']}/reports",headers=author,json={"reason":"Revisión QA"})
    call("POST",f"/admin/reviews/{vote['id']}/actions",headers=moderator,json={"action":"approve"})
    call("DELETE",f"/routes/{rid}/reviews/me",headers=visitor)
    call("POST","/me/history",201,visitor,json={"routeId":rid})
    assert call("GET","/me/history",headers=visitor)[0]["route"]["id"]==rid
    alert=call("GET","/me/notifications",headers=author)[0]
    call("PATCH",f"/me/notifications/{alert['id']}",headers=author)
    call("PATCH","/me/notifications",headers=author)
    assert all(n["read"] for n in call("GET","/me/notifications",headers=author))
    incident=call("POST","/incidents",201,visitor,json={"routeId":rid,"description":"Incidencia QA"})
    call("POST",f"/admin/incidents/{incident['id']}/actions",headers=moderator,json={"action":"cerrada"})
    assert any(i["id"]==incident["id"] and i["status"]=="cerrada" for i in call("GET","/admin/overview",headers=moderator)["incidents"])
    checked=call("GET",f"/routes/{rid}",headers=author)
    assert checked["creator_id"]==a and checked["title"]==prefix+" editada"
    call("DELETE",f"/routes/{rid}",403,visitor)
    call("DELETE",f"/routes/{rid}",headers=author)
    call("GET",f"/routes/{rid}",404,visitor)
    call("POST","/auth/logout",headers=author)
    call("GET","/me",401,author)


def test_photo_publication_lifecycle(api):
    from io import BytesIO
    from PIL import Image
    prefix="QA-fotos-"+uuid4().hex[:12]

    def account(label):
        response=api.post("/api/v1/auth/register",json={"name":prefix+label,"email":prefix+label+"@example.test","password":secrets.token_urlsafe(24)})
        assert response.status_code==201
        result=response.json()
        return result["user"]["id"],{"Authorization":"Bearer "+result["access_token"]}

    uid,owner=account("autor")
    _,other=account("visitante")
    def upload(raw):
        return api.post("/api/v1/photos",headers=owner,files={"file":("imagen.jpg",raw,"image/jpeg")})

    assert upload(b"archivo sin imagen").status_code==422
    assert upload(b"0"*5_000_001).status_code==413
    ids=[]
    for fmt in ("PNG","JPEG","WEBP"):
        data=BytesIO()
        Image.new("RGB",(32,16),"blue").save(data,fmt)
        response=upload(data.getvalue())
        assert response.status_code==201
        ids.append(response.json()["id"])
    def read_photo(pid):
        return api.get("/api/v1/photos/"+pid)
    assert read_photo(ids[0]).status_code==404
    category=api.get("/api/v1/categories",headers=owner).json()[0]["name"]
    body={"title":prefix,"category":category,"description":"Prueba de fotografías.",
          "photos":ids,"waypoints":[{"name":prefix+" A","lat":-18.01,"lng":-70.25},{"name":prefix+" B","lat":-18.02,"lng":-70.24}]}
    assert api.post("/api/v1/routes",headers=other,json=body).status_code==422
    assert api.get("/api/v1/me/routes",headers=other).json()==[]
    created=api.post("/api/v1/routes",headers=owner,json=body)
    assert created.status_code==201
    assert created.json()["photos"]==ids
    path="/api/v1/routes/"+str(created.json()["id"])
    for pid in ids:
        response=read_photo(pid)
        assert response.status_code==200
        assert response.headers["content-type"]=="image/jpeg"
        with Image.open(BytesIO(response.content)) as img:
            assert img.size==(32,16) and img.format=="JPEG"
    body["photos"]=[ids[2],ids[0]]
    assert api.patch(path,headers=owner,json=body).json()["photos"]==body["photos"]
    assert read_photo(ids[1]).status_code==404
    assert api.patch(path,headers=owner,json=dict(body,photos=[ids[0]]*5)).status_code==422
    verified=api.get(path,headers=owner).json()
    assert verified["creator_id"]==uid and verified["title"]==prefix and verified["photos"]==body["photos"]
    assert api.delete(path,headers=owner).status_code==200
    assert all(read_photo(pid).status_code==404 for pid in ids)
