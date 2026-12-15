"""Ampliación del esquema public existente de Tacna GO."""
from alembic import op
from sqlalchemy import text

revision = "001_integracion"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Un error de integridad revierte toda la revisión, incluidos los objetos nuevos.
    op.execute("SET LOCAL lock_timeout = '5s'")
    for statement in DDL.split(";"):
        if statement.strip():
            op.execute(text(statement))


def downgrade():
    raise RuntimeError("La reversión elimina datos de sesiones y comunidad. Restaurar el respaldo aprobado en una instancia independiente.")


DDL = """
CREATE SCHEMA tacna_private;
REVOKE ALL ON SCHEMA tacna_private FROM PUBLIC;
CREATE TABLE tacna_private.profiles (
 user_id integer PRIMARY KEY REFERENCES public.users ON DELETE CASCADE,
 role text NOT NULL DEFAULT 'user' CHECK(role IN ('user','admin')),
 location text NOT NULL DEFAULT '', preferences jsonb NOT NULL DEFAULT '[]'
);
CREATE TABLE tacna_private.sessions (
 digest text PRIMARY KEY, user_id integer NOT NULL REFERENCES public.users ON DELETE CASCADE,
 expires_at timestamptz NOT NULL
);
CREATE INDEX ix_sessions_user ON tacna_private.sessions(user_id);
CREATE TABLE tacna_private.route_settings (
 route_id integer PRIMARY KEY REFERENCES public.routes ON DELETE CASCADE,
 hidden boolean NOT NULL DEFAULT false
);
CREATE TABLE tacna_private.photos (
 id uuid PRIMARY KEY, owner_id integer NOT NULL REFERENCES public.users,
 route_id integer REFERENCES public.routes ON DELETE CASCADE, position integer
);
CREATE TABLE tacna_private.collections (
 id serial PRIMARY KEY, user_id integer NOT NULL REFERENCES public.users ON DELETE CASCADE,
 name text NOT NULL, visibility text NOT NULL DEFAULT 'private' CHECK(visibility IN ('public','private'))
);
CREATE TABLE tacna_private.collection_items (
 collection_id integer NOT NULL REFERENCES tacna_private.collections ON DELETE CASCADE,
 route_id integer NOT NULL REFERENCES public.routes ON DELETE CASCADE, PRIMARY KEY(collection_id,route_id)
);
CREATE TABLE tacna_private.reports (
 review_id integer PRIMARY KEY REFERENCES public.reviews ON DELETE CASCADE, reporter_id integer NOT NULL REFERENCES public.users,
 reason text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE tacna_private.incidents (
 id serial PRIMARY KEY, reporter_id integer NOT NULL REFERENCES public.users, route_id integer REFERENCES public.routes ON DELETE SET NULL,
 title text NOT NULL, description text NOT NULL, status text NOT NULL DEFAULT 'abierta'
 CHECK(status IN ('abierta','en atención','cerrada')), created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE tacna_private.moderation_log (
 id bigserial PRIMARY KEY, admin_id integer NOT NULL REFERENCES public.users, resource text NOT NULL,
 resource_id integer NOT NULL, action text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.notifications ADD COLUMN actor_id integer REFERENCES public.users, ADD COLUMN type text NOT NULL DEFAULT 'system';
ALTER TABLE public.reviews ADD COLUMN created_at timestamptz DEFAULT now(), ADD CONSTRAINT uq_review_vote UNIQUE(user_id,route_id), ADD CONSTRAINT ck_review_stars CHECK(rating BETWEEN 1 AND 5);
ALTER TABLE public.followers ADD CONSTRAINT uq_follow_pair UNIQUE(follower_id,followed_id), ADD CONSTRAINT ck_follow_distinct CHECK(follower_id<>followed_id);
CREATE VIEW tacna_private.publications AS
SELECT r.id,r.creator_id,u.name AS creator_name,r.title,r.description,c.name AS category,r.start,r.destination,
 r.distance_km,r.duration_min,r.rating,r.created_at,coalesce(s.hidden,false) AS hidden,
 coalesce((SELECT jsonb_agg(jsonb_build_object('name',p.name,'lat',p.latitude,'lng',p.longitude) ORDER BY rp."order",rp.id)
 FROM route_points rp JOIN pois p ON p.id=rp.poi_id WHERE rp.route_id=r.id),'[]') AS waypoints,
 coalesce((SELECT jsonb_agg(ph.id ORDER BY ph.position) FROM tacna_private.photos ph WHERE ph.route_id=r.id),'[]') AS photos,
 (SELECT count(*) FROM reviews v WHERE v.route_id=r.id) AS review_count,
 (SELECT count(*) FROM route_likes l WHERE l.route_id=r.id) AS like_count
FROM routes r JOIN users u ON u.id=r.creator_id JOIN categories c ON c.id=r.category_id
LEFT JOIN tacna_private.route_settings s ON s.route_id=r.id;
"""
