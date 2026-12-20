"""Actor-scoped service boundary. Context is supplied by trusted authentication,
not constructed from unverified HTTP parameters. No identity provider yet."""
from dataclasses import dataclass
from uuid import UUID

from .ingress import _context


class AccessDenied(Exception):
    pass


@dataclass(frozen=True)
class ActorContext:
    tenant_id: UUID
    actor_id: UUID
    request_id: UUID
    role: str

    def __post_init__(self):
        if (not all(isinstance(x,UUID) for x in (self.tenant_id,self.actor_id,self.request_id))
                or self.role not in ("physician","scientific","privacy")):
            raise AccessDenied("invalid_actor_context")


def require_role(conn, ctx, role):
    _context(conn,ctx)
    if getattr(ctx,"role",getattr(ctx,"source_role",None)) != role or not conn.execute("""
        SELECT 1 FROM uc.tenant_memberships m JOIN uc.actors a USING(actor_id)
        WHERE m.tenant_id=%s AND m.actor_id=%s AND m.role_code=%s AND m.active AND a.active
          AND uc.allowed_tenant(m.tenant_id,false)""",
        (ctx.tenant_id,ctx.actor_id,role)).fetchone():
        raise AccessDenied("actor_role_denied")


def authenticated_context(conn,request_id):
    """Resolve identity from the actual DB login, not command arguments."""
    with conn.transaction():
        row=conn.execute("SELECT * FROM uc.authenticated_identity()").fetchone()
        if row is None:
            raise AccessDenied("login_not_bound")
        return ActorContext(row[0],row[1],request_id,row[2])


def record_denial(conn,ctx,operation,role):
    # Unknown identities cannot be attributed to a tenant. Never log target IDs.
    try:
        if conn.info.transaction_status.name=="IDLE":
            with conn.transaction():
                _context(conn,ctx)
                conn.execute("SELECT uc.record_denied_access(%s,%s)",(operation,role))
    except Exception:
        pass
