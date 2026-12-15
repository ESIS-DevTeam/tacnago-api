from fastapi import APIRouter, Depends, HTTPException
from repositories.integration import database, execute, rows, one, require
from services.identity import admin
from services.publications import profile, publications, delete_route
from api.v1.routes.interactions import average
from schemas.integration import Action

router=APIRouter(prefix="/admin")

@router.get("/overview")
def overview(actor=Depends(admin),db=Depends(database)):
    users=[profile(db,r.id,actor) for r in rows(db,"SELECT id FROM users ORDER BY id")]
    routes=publications(db,actor.id,include_hidden=True)
    reports=rows(db,"""SELECT v.*,u.name AS user_name,'reported' AS status,
        jsonb_build_object('reason',r.reason,'created_at',r.created_at,'reporter_id',r.reporter_id) AS report
        FROM tacna_private.reports r JOIN reviews v ON v.id=r.review_id JOIN users u ON u.id=v.user_id ORDER BY r.created_at""")
    incidents=rows(db,"SELECT * FROM tacna_private.incidents ORDER BY created_at DESC")
    return {"users":[u for u in users if u["role"]!="admin"],"routes":routes,"reviews":reports,"incidents":incidents,
            "statistics":{"users":len(users),"routes":len(routes),"reports":len(reports),"incidents":len(incidents)}}

@router.post("/{group}/{rid}/actions")
def moderate(group:str,rid:int,data:Action,actor=Depends(admin),db=Depends(database)):
    action=data.action
    if group=="users" and action in ("suspend","activate"):
        require(one(db,"""UPDATE users SET is_active=:active WHERE id=:rid AND NOT EXISTS
            (SELECT FROM tacna_private.profiles WHERE user_id=:rid AND role='admin') RETURNING id""",active=action=="activate",rid=rid))
        if action=="suspend": execute(db,"DELETE FROM tacna_private.sessions WHERE user_id=:rid",rid=rid)
    elif group=="routes" and action in ("hide","delete"):
        require(one(db,"SELECT id FROM routes WHERE id=:rid FOR UPDATE",rid=rid))
        if action=="delete": delete_route(db,rid)
        else: execute(db,"INSERT INTO tacna_private.route_settings VALUES(:rid,true) ON CONFLICT(route_id) DO UPDATE SET hidden=true",rid=rid)
    elif group=="reviews" and action in ("approve","delete"):
        review=require(one(db,"SELECT route_id FROM reviews WHERE id=:rid",rid=rid))
        execute(db,"SELECT id FROM routes WHERE id=:rid FOR UPDATE",rid=review.route_id)
        require(one(db,"DELETE FROM tacna_private.reports WHERE review_id=:rid RETURNING review_id",rid=rid))
        if action=="delete":
            execute(db,"DELETE FROM reviews WHERE id=:rid",rid=rid)
            average(db,review.route_id)
    elif group=="incidents" and action in ("en atención","cerrada"):
        require(one(db,"UPDATE tacna_private.incidents SET status=:action WHERE id=:rid AND status<>'cerrada' RETURNING id",rid=rid,action=action))
    else:
        raise HTTPException(422,"Acción no válida.")
    execute(db,"INSERT INTO tacna_private.moderation_log(admin_id,resource,resource_id,action) VALUES(:uid,:resource,:rid,:action)",
            uid=actor.id,resource=group,rid=rid,action=action)
    db.commit()
    return {"ok":True}
