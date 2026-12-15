from fastapi import APIRouter, Depends, HTTPException
from repositories.integration import database,rows,one,execute,require,notify
from services.identity import member
from services.publications import lock_route,publication,publications
from schemas.integration import Like, Favorite, Collection, Vote, Visit, Report, Incident

router=APIRouter()

def reviews(db,rid):
    return rows(db,"""SELECT v.id,v.user_id,v.route_id,u.name AS user_name,v.comment,v.rating,v.created_at,
        CASE WHEN p.review_id IS NULL THEN 'approved' ELSE 'reported' END AS status
        FROM reviews v JOIN users u ON u.id=v.user_id LEFT JOIN tacna_private.reports p ON p.review_id=v.id
        WHERE v.route_id=:rid ORDER BY v.created_at DESC,v.id DESC""",rid=rid)

def average(db,rid):
    execute(db,"UPDATE routes SET rating=coalesce((SELECT round(avg(rating),1) FROM reviews WHERE route_id=:rid),0) WHERE id=:rid",rid=rid)

@router.get("/routes/{rid}/reviews")
def read_reviews(rid:int,actor=Depends(member),db=Depends(database)):
    publication(db,actor.id,rid)
    return reviews(db,rid)

@router.put("/routes/{rid}/reviews/me")
def vote(rid:int,data:Vote,actor=Depends(member),db=Depends(database)):
    route=lock_route(db,rid)
    item=one(db,"""INSERT INTO reviews(route_id,user_id,rating,comment) VALUES(:rid,:uid,:rating,:comment)
        ON CONFLICT(user_id,route_id) DO UPDATE SET rating=excluded.rating,comment=excluded.comment RETURNING id""",
        rid=rid,uid=actor.id,**data.model_dump())
    average(db,rid)
    notify(db,route.creator_id,actor.id,"review","Valoración de tu ruta",route.title,rid)
    result=next(r for r in reviews(db,rid) if r.id==item.id)
    db.commit()
    return result

@router.delete("/routes/{rid}/reviews/me")
def remove_vote(rid:int,actor=Depends(member),db=Depends(database)):
    lock_route(db,rid)
    execute(db,"DELETE FROM reviews WHERE route_id=:rid AND user_id=:uid",rid=rid,uid=actor.id)
    average(db,rid)
    db.commit()
    return {"deleted":True}

@router.put("/routes/{rid}/like")
def like(rid:int,data:Like,actor=Depends(member),db=Depends(database)):
    route=lock_route(db,rid)
    if data.liked:
        changed=execute(db,"INSERT INTO route_likes(user_id,route_id) VALUES(:uid,:rid) ON CONFLICT DO NOTHING",uid=actor.id,rid=rid)
        if changed.rowcount: notify(db,route.creator_id,actor.id,"like","Me gusta en tu ruta",route.title,rid)
    else:
        execute(db,"DELETE FROM route_likes WHERE route_id=:rid AND user_id=:uid",uid=actor.id,rid=rid)
    count=one(db,"SELECT count(*) AS n FROM route_likes WHERE route_id=:rid",rid=rid).n
    db.commit()
    return {"liked":data.liked,"count":count}

def library(db,uid):
    favorites=[r.route_id for r in rows(db,"""SELECT s.route_id FROM route_saves s JOIN tacna_private.publications p ON p.id=s.route_id
        WHERE user_id=:uid AND NOT p.hidden ORDER BY s.id""",uid=uid)]
    collections=rows(db,"""SELECT c.id,c.name,c.visibility,ARRAY(SELECT i.route_id FROM tacna_private.collection_items i
        WHERE i.collection_id=c.id AND i.route_id=ANY(CAST(:fav AS int[])) ORDER BY i.route_id) AS route_ids
        FROM tacna_private.collections c WHERE user_id=:uid ORDER BY c.id""",uid=uid,fav=favorites)
    return {"favorites":favorites,"collections":collections}

@router.get("/me/library")
def get_library(actor=Depends(member),db=Depends(database)):
    return library(db,actor.id)

@router.put("/me/favorites/{rid}")
def favorite(rid:int,data:Favorite,actor=Depends(member),db=Depends(database)):
    lock_route(db,rid)
    execute(db,"SELECT id FROM users WHERE id=:uid FOR UPDATE",uid=actor.id)
    if data.saved:
        execute(db,"INSERT INTO route_saves(user_id,route_id) VALUES(:uid,:rid) ON CONFLICT DO NOTHING",uid=actor.id,rid=rid)
    else:
        execute(db,"DELETE FROM route_saves WHERE user_id=:uid AND route_id=:rid",uid=actor.id,rid=rid)
        execute(db,"""DELETE FROM tacna_private.collection_items WHERE route_id=:rid AND collection_id IN
            (SELECT id FROM tacna_private.collections WHERE user_id=:uid)""",rid=rid,uid=actor.id)
    result=library(db,actor.id)
    db.commit()
    return result

@router.post("/me/collections")
@router.put("/me/collections/{cid}")
def save_collection(data:Collection,cid:int|None=None,actor=Depends(member),db=Depends(database)):
    execute(db,"SELECT id FROM users WHERE id=:uid FOR UPDATE",uid=actor.id)
    if not set(data.route_ids)<=set(library(db,actor.id)["favorites"]):
        raise HTTPException(422,"Guarda primero las rutas de la colección.")
    if cid is None:
        cid=one(db,"INSERT INTO tacna_private.collections(user_id,name,visibility) VALUES(:uid,:name,:vis) RETURNING id",
                uid=actor.id,name=data.name,vis=data.visibility).id
    else:
        require(one(db,"UPDATE tacna_private.collections SET name=:name,visibility=:vis WHERE user_id=:uid AND id=:cid RETURNING id",
                    cid=cid,uid=actor.id,name=data.name,vis=data.visibility))
        execute(db,"DELETE FROM tacna_private.collection_items WHERE collection_id=:cid",cid=cid)
    for rid in set(data.route_ids):
        execute(db,"INSERT INTO tacna_private.collection_items VALUES(:cid,:rid)",cid=cid,rid=rid)
    result=library(db,actor.id)
    db.commit()
    return result

@router.delete("/me/collections/{cid}")
def remove_collection(cid:int,actor=Depends(member),db=Depends(database)):
    require(one(db,"DELETE FROM tacna_private.collections WHERE id=:cid AND user_id=:uid RETURNING id",cid=cid,uid=actor.id))
    result=library(db,actor.id)
    db.commit()
    return result

@router.get("/users/{uid}/collections")
def public_collections(uid:int,actor=Depends(member),db=Depends(database)):
    return rows(db,"""SELECT c.id,c.name,coalesce((SELECT jsonb_agg(jsonb_build_object('id',p.id,'title',p.title) ORDER BY p.id)
        FROM tacna_private.collection_items i JOIN tacna_private.publications p ON p.id=i.route_id
        WHERE i.collection_id=c.id AND NOT p.hidden),'[]') AS routes FROM tacna_private.collections c
        WHERE c.user_id=:uid AND c.visibility='public' ORDER BY c.id""",uid=uid)

@router.post("/me/history",status_code=201)
def complete(data:Visit,actor=Depends(member),db=Depends(database)):
    lock_route(db,data.route_id)
    result=one(db,"INSERT INTO travel_history(user_id,route_id) VALUES(:uid,:rid) RETURNING id,route_id,completed_at",uid=actor.id,rid=data.route_id)
    db.commit()
    return result

@router.get("/me/history")
def history(actor=Depends(member),db=Depends(database)):
    items=rows(db,"SELECT id,user_id,route_id,completed_at FROM travel_history WHERE user_id=:uid ORDER BY completed_at DESC,id DESC",uid=actor.id)
    routes={r["id"]:r for r in publications(db,actor.id)}
    return [dict(h,route=routes[h.route_id]) for h in items if h.route_id in routes]

@router.get("/me/notifications")
def notifications(actor=Depends(member),db=Depends(database)):
    return rows(db,"""SELECT id,user_id,actor_id,route_id,type,title,message,is_read AS read,created_at
        FROM notifications WHERE user_id=:uid ORDER BY created_at DESC,id DESC""",uid=actor.id)

@router.patch("/me/notifications")
def read_all(actor=Depends(member),db=Depends(database)):
    execute(db,"UPDATE notifications SET is_read=true WHERE user_id=:uid AND NOT is_read",uid=actor.id)
    db.commit()
    return {"read":True}

@router.patch("/me/notifications/{nid}")
def read_one(nid:int,actor=Depends(member),db=Depends(database)):
    require(one(db,"UPDATE notifications SET is_read=true WHERE id=:nid AND user_id=:uid RETURNING id",nid=nid,uid=actor.id))
    db.commit()
    return {"read":True}

@router.post("/reviews/{vid}/reports")
def report(vid:int,data:Report,actor=Depends(member),db=Depends(database)):
    review=require(one(db,"SELECT route_id,user_id FROM reviews WHERE id=:vid",vid=vid))
    publication(db,actor.id,review.route_id)
    if review.user_id==actor.id: raise HTTPException(422,"Selecciona una reseña ajena.")
    execute(db,"""INSERT INTO tacna_private.reports(review_id,reporter_id,reason) VALUES(:vid,:uid,:reason)
        ON CONFLICT DO NOTHING""",vid=vid,uid=actor.id,reason=data.reason)
    db.commit()
    return {"reported":True}

@router.post("/incidents",status_code=201)
def incident(data:Incident,actor=Depends(member),db=Depends(database)):
    route=lock_route(db,data.route_id)
    result=one(db,"""INSERT INTO tacna_private.incidents(reporter_id,route_id,title,description)
        VALUES(:uid,:rid,:title,:description) RETURNING id,status""",uid=actor.id,rid=data.route_id,title=route.title,description=data.description)
    db.commit()
    return result
