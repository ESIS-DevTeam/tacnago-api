"""Consultas compartidas. La dependencia de sesión controla la transacción."""
from fastapi import HTTPException
from sqlalchemy import text
from db.base import SessionLocal


def database():
    with SessionLocal() as db:
        yield db


def rows(db, sql, **params):
    return db.execute(text(sql), params).mappings().all()


def one(db, sql, **params):
    return db.execute(text(sql), params).mappings().first()


def execute(db, sql, **params):
    return db.execute(text(sql), params)


def require(row):
    if row is None:
        raise HTTPException(404, "Recurso no disponible.")
    return row


def notify(db, recipient, actor, kind, title, message, route=None):
    if recipient != actor:
        execute(db, """INSERT INTO notifications(user_id,actor_id,type,title,message,route_id,is_read)
                VALUES (:recipient,:actor,:kind,:title,:message,:route,false)""",
                recipient=recipient, actor=actor, kind=kind, title=title, message=message, route=route)
