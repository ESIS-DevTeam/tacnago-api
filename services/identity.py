import base64
import hashlib
import hmac
import secrets
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from repositories.integration import database, execute, one

bearer = HTTPBearer(auto_error=False)
DENIED = "Tu sesión ha vencido."


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=1, maxmem=67108864)
    return "scrypt1$" + base64.b64encode(salt + digest).decode()


def verifies(password, encoded):
    if not encoded.startswith("scrypt1$"):
        return False
    try:
        data = base64.b64decode(encoded.split("$", 1)[1], validate=True)
        digest = hashlib.scrypt(password.encode(), salt=data[:16], n=32768, r=8, p=1, maxmem=67108864)
        return hmac.compare_digest(digest, data[16:])
    except ValueError:
        return False


def token_digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def issue(db, uid):
    token = secrets.token_urlsafe(48)
    execute(db, """INSERT INTO tacna_private.sessions VALUES (:digest,:uid,now()+interval '12 hours')""",
            digest=token_digest(token), uid=uid)
    return token


def identity(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db=Depends(database)):
    if not credentials:
        raise HTTPException(401, DENIED)
    actor = one(db, """SELECT u.id, coalesce(p.role,'user') AS role, s.digest
        FROM tacna_private.sessions s JOIN users u ON u.id=s.user_id
        LEFT JOIN tacna_private.profiles p ON p.user_id=u.id
        WHERE s.digest=:digest AND u.is_active AND s.expires_at>now()""",
        digest=token_digest(credentials.credentials))
    if not actor:
        raise HTTPException(401, DENIED)
    return actor


def member(actor=Depends(identity)):
    if actor.role != "user":
        raise HTTPException(403, "Se requiere una cuenta de usuario.")
    return actor


def admin(actor=Depends(identity)):
    if actor.role != "admin":
        raise HTTPException(403, "Se requiere administración.")
    return actor
