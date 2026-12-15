from math import cos, hypot, pi
from fastapi import HTTPException
from repositories.integration import execute, one, rows, require, notify

def publications(db, uid, *, rid=None, creator=None, include_hidden=False):
    items = rows(db, """SELECT p.*, EXISTS(SELECT FROM route_likes l WHERE l.route_id=p.id AND l.user_id=:uid) AS liked
        FROM tacna_private.publications p WHERE (:include_hidden OR NOT p.hidden)
        AND (CAST(:rid AS int) IS NULL OR p.id=:rid)
        AND (CAST(:creator AS int) IS NULL OR p.creator_id=:creator)
        ORDER BY p.created_at DESC, p.id DESC""", uid=uid, rid=rid, creator=creator, include_hidden=include_hidden)
    return [dict(r, stops=[p["name"] for p in r.waypoints] or [v for v in [r.start,r.destination] if v],
                 geometry={"type":"LineString","coordinates":[[p["lng"],p["lat"]] for p in r.waypoints]}) for r in items]


def publication(db, uid, rid):
    result = publications(db, uid, rid=rid)
    return require(result[0] if result else None)


def lock_route(db, rid, owner=None):
    route = require(one(db, """SELECT r.id,r.creator_id,r.title FROM routes r
        WHERE r.id=:rid AND NOT EXISTS(SELECT FROM tacna_private.route_settings s WHERE s.route_id=r.id AND s.hidden)
        FOR UPDATE OF r""",rid=rid))
    if owner is not None and route.creator_id != owner:
        raise HTTPException(403, "Solo puedes modificar tus rutas.")
    return route


def save_route(db, uid, data, rid=None):
    category = require(one(db,"SELECT id FROM categories WHERE name=:name", name=data.category))
    points = data.waypoints
    distance = round(sum(111.2*hypot(b.lat-a.lat,(b.lng-a.lng)*cos((a.lat+b.lat)*pi/360))
                         for a,b in zip(points,points[1:])),2)
    if not distance:
        raise HTTPException(422,"Selecciona puntos distintos.")
    values = dict(title=data.title,description=data.description,category=category.id,start=points[0].name,
                  end=points[-1].name,km=distance,minutes=max(1,round(distance*5)))
    creating = rid is None
    if creating:
        rid=one(db,"""INSERT INTO routes(title,description,category_id,start,destination,distance_km,duration_min,creator_id,rating,fare)
            VALUES (:title,:description,:category,:start,:end,:km,:minutes,:uid,0,0) RETURNING id""",uid=uid,**values).id
    else:
        lock_route(db,rid,uid)
        execute(db,"""UPDATE routes SET title=:title,description=:description,category_id=:category,start=:start,
            destination=:end,distance_km=:km,duration_min=:minutes WHERE id=:rid""",rid=rid,**values)
        execute(db,"DELETE FROM route_points WHERE route_id=:rid",rid=rid)
    for order,p in enumerate(points):
        poi=one(db,"SELECT id FROM pois WHERE name=:name AND latitude=:lat AND longitude=:lng ORDER BY id LIMIT 1",**p.model_dump())
        if not poi:
            poi=one(db,"INSERT INTO pois(name,latitude,longitude) VALUES (:name,:lat,:lng) RETURNING id",**p.model_dump())
        execute(db,'INSERT INTO route_points(route_id,poi_id,"order") VALUES (:rid,:pid,:pos)',rid=rid,pid=poi.id,pos=order)
    execute(db,"UPDATE tacna_private.photos SET route_id=NULL,position=NULL WHERE route_id=:rid",rid=rid)
    for pos,photo in enumerate(data.photos):
        changed=execute(db,"""UPDATE tacna_private.photos SET route_id=:rid,position=:pos
            WHERE id=:photo AND owner_id=:uid AND route_id IS NULL""",photo=photo,uid=uid,rid=rid,pos=pos)
        if not changed.rowcount: raise HTTPException(422,"Fotografía no disponible.")
    if creating:
        for follower in rows(db,"SELECT follower_id FROM followers WHERE followed_id=:uid",uid=uid):
            notify(db,follower.follower_id,uid,"route","Nueva ruta",data.title,rid)
    return publication(db,uid,rid)


def delete_route(db,rid):
    for table in ("travel_history","notifications"):
        execute(db,f"UPDATE {table} SET route_id=NULL WHERE route_id=:rid",rid=rid)
    execute(db,"DELETE FROM reviews WHERE route_id=:rid",rid=rid)
    execute(db,"DELETE FROM routes WHERE id=:rid",rid=rid)


def profile(db, target, actor):
    p=require(one(db,"""SELECT u.id,u.name,u.avatar,u.bio,u.email,u.is_active,coalesce(p.location,'') AS location,
        coalesce(p.preferences,'[]') AS preferences,coalesce(p.role,'user') AS role,
        (SELECT count(*) FROM tacna_private.publications WHERE creator_id=u.id AND NOT hidden) AS created_routes,
        (SELECT count(*) FROM travel_history WHERE user_id=u.id) AS completed_trips,
        EXISTS(SELECT FROM followers WHERE follower_id=:viewer AND followed_id=u.id) AS is_following
        FROM users u LEFT JOIN tacna_private.profiles p ON p.user_id=u.id WHERE u.id=:target""",target=target,viewer=actor["id"]))
    result=dict(p,status="active" if p.is_active else "suspended")
    if actor["id"]!=target and actor["role"]!="admin":
        if not p.is_active or p.role=="admin": raise HTTPException(404,"Perfil no disponible.")
        result.pop("email")
    return result
