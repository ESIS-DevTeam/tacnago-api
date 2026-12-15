import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from repositories.integration import database, rows, one, execute, require, notify
from schemas.integration import Login, Register, Profile
from services.identity import member, identity, hash_password, verifies, issue
from services.publications import profile, publications

router=APIRouter()

def session(db,uid):
    actor={"id":uid,"role":"user"}
    result={"access_token":issue(db,uid),"user":profile(db,uid,actor)}
    db.commit()
    return result

@router.post("/auth/register",status_code=201)
def register(data:Register,db=Depends(database)):
    email=data.email.lower()
    if one(db,"SELECT id FROM users WHERE lower(email)=:email",email=email):
        raise HTTPException(409,"El correo ya está registrado.")
    try:
        uid=one(db,"""INSERT INTO users(name,email,password,is_active) VALUES (:name,:email,:password,true) RETURNING id""",
                name=data.name,email=email,password=hash_password(data.password)).id
        return session(db,uid)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,"El correo ya está registrado.")

@router.post("/auth/login")
def login(data:Login,db=Depends(database)):
    user=one(db,"SELECT id,password,is_active FROM users WHERE lower(email)=:email",email=data.email.lower())
    if not user or not verifies(data.password,user.password):
        raise HTTPException(401,"Correo o contraseña incorrectos.")
    if not user.is_active: raise HTTPException(403,"Cuenta suspendida.")
    return session(db,user.id)

@router.get("/me")
def me(actor=Depends(identity),db=Depends(database)):
    return profile(db,actor.id,actor)

@router.post("/auth/logout")
def logout(actor=Depends(identity),db=Depends(database)):
    execute(db,"DELETE FROM tacna_private.sessions WHERE digest=:d",d=actor.digest)
    db.commit()
    return {"ok":True}

@router.patch("/me")
def edit(data:Profile,actor=Depends(member),db=Depends(database)):
    allowed={r.name for r in rows(db,"SELECT name FROM categories")}
    if set(data.preferences)-allowed: raise HTTPException(422,"Categoría desconocida.")
    execute(db,"UPDATE users SET name=:name,bio=:bio,avatar=:avatar WHERE id=:uid",
            name=data.name,bio=data.bio,avatar=data.avatar,uid=actor.id)
    execute(db,"""INSERT INTO tacna_private.profiles(user_id,location,preferences) VALUES (:uid,:loc,CAST(:pref AS jsonb))
        ON CONFLICT (user_id) DO UPDATE SET location=excluded.location,preferences=excluded.preferences""",
        uid=actor.id,loc=data.location or "",pref=json.dumps(data.preferences))
    result=profile(db,actor.id,actor)
    db.commit()
    return result

@router.get("/users/{uid}")
def public_profile(uid:int,actor=Depends(member),db=Depends(database)):
    return profile(db,uid,actor)

@router.get("/me/community")
def community(search:str="",actor=Depends(member),db=Depends(database)):
    users=rows(db,"""SELECT u.id FROM users u LEFT JOIN tacna_private.profiles p ON p.user_id=u.id
        WHERE u.is_active AND u.id<>:uid AND coalesce(p.role,'user')='user' AND u.name ILIKE :s ORDER BY u.name,u.id""",
        uid=actor.id,s="%"+search+"%")
    return [profile(db,u.id,actor) for u in users]

@router.get("/users/{uid}/followers")
def followers(uid:int,actor=Depends(member),db=Depends(database)):
    profile(db,uid,actor)
    return [r.follower_id for r in rows(db,"SELECT follower_id FROM followers WHERE followed_id=:uid",uid=uid)]

@router.get("/users/{uid}/following")
def following(uid:int,actor=Depends(member),db=Depends(database)):
    profile(db,uid,actor)
    return [r.followed_id for r in rows(db,"SELECT followed_id FROM followers WHERE follower_id=:uid",uid=uid)]

@router.put("/me/following/{target}")
def follow(target:int,actor=Depends(member),db=Depends(database)):
    if target==actor.id: raise HTTPException(422,"Selecciona otro usuario.")
    profile(db,target,actor)
    added=execute(db,"INSERT INTO followers(follower_id,followed_id) VALUES(:uid,:target) ON CONFLICT DO NOTHING",uid=actor.id,target=target)
    if added.rowcount: notify(db,target,actor.id,"follow","Nuevo seguidor","Tienes un nuevo seguidor.")
    db.commit()
    return {"following":True}

@router.delete("/me/following/{target}")
def unfollow(target:int,actor=Depends(member),db=Depends(database)):
    execute(db,"DELETE FROM followers WHERE follower_id=:uid AND followed_id=:target",uid=actor.id,target=target)
    db.commit()
    return {"following":False}
