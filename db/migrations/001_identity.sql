BEGIN;
-- Run as migration administrator, never as an application login.
CREATE ROLE uc_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE uc_auditor NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE uc_security NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE SCHEMA uc;
REVOKE ALL ON SCHEMA uc FROM PUBLIC;
GRANT USAGE ON SCHEMA uc TO uc_runtime, uc_auditor, uc_security;
SET LOCAL search_path = uc, pg_catalog;

CREATE TABLE tenants (
    tenant_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_code text NOT NULL UNIQUE CHECK (tenant_code ~ '^[A-Z0-9_-]{1,40}$'),
    active boolean NOT NULL DEFAULT true
);
CREATE TABLE actors (
    actor_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    subject_ref uuid NOT NULL UNIQUE,
    active boolean NOT NULL DEFAULT true
);
CREATE TABLE tenant_memberships (
    tenant_id uuid NOT NULL REFERENCES tenants,
    actor_id uuid NOT NULL REFERENCES actors,
    role_code text NOT NULL CHECK (role_code IN
        ('integration','worker','physician','scientific','privacy','auditor')),
    active boolean NOT NULL DEFAULT true,
    PRIMARY KEY (tenant_id, actor_id, role_code)
);

-- Context is set by trusted backend after authentication, never from an
-- unverified request. Missing context denies access; malformed UUID fails closed.
CREATE FUNCTION current_tenant() RETURNS uuid LANGUAGE sql STABLE
SET search_path = pg_catalog AS $$
    SELECT nullif(current_setting('uc.tenant_id', true), '')::uuid
$$;
CREATE FUNCTION current_actor() RETURNS uuid LANGUAGE sql STABLE
SET search_path = pg_catalog AS $$
    SELECT nullif(current_setting('uc.actor_id', true), '')::uuid
$$;

ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenants FORCE ROW LEVEL SECURITY;
ALTER TABLE actors ENABLE ROW LEVEL SECURITY;
ALTER TABLE actors FORCE ROW LEVEL SECURITY;
ALTER TABLE tenant_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_memberships FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_self ON tenants FOR SELECT TO uc_runtime, uc_auditor
    USING (tenant_id = uc.current_tenant() AND active AND EXISTS (
        SELECT 1 FROM uc.tenant_memberships m WHERE m.tenant_id = tenants.tenant_id
        AND m.actor_id = uc.current_actor() AND m.active
    ));
CREATE POLICY actor_self ON actors FOR SELECT TO uc_runtime, uc_auditor
    USING (actor_id = uc.current_actor() AND active);
CREATE POLICY membership_self ON tenant_memberships FOR SELECT TO uc_runtime, uc_auditor
    USING (tenant_id = uc.current_tenant() AND actor_id = uc.current_actor() AND active);
GRANT SELECT ON tenants, actors, tenant_memberships TO uc_runtime, uc_auditor;

CREATE FUNCTION allowed_tenant(target uuid, audit_only boolean)
RETURNS boolean LANGUAGE sql STABLE SECURITY INVOKER
SET search_path = pg_catalog, uc AS $$
    SELECT target = uc.current_tenant()
       AND EXISTS (SELECT 1 FROM uc.tenants t WHERE t.tenant_id = target AND t.active)
       AND EXISTS (SELECT 1 FROM uc.actors a WHERE a.actor_id = uc.current_actor() AND a.active)
       AND EXISTS (
          SELECT 1 FROM uc.tenant_memberships m
          WHERE m.tenant_id = target AND m.actor_id = uc.current_actor() AND m.active
            AND ((audit_only AND m.role_code = 'auditor')
              OR (NOT audit_only AND m.role_code <> 'auditor'))
       )
$$;
REVOKE ALL ON FUNCTION current_tenant(), current_actor(), allowed_tenant(uuid, boolean) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION current_tenant(), current_actor(), allowed_tenant(uuid, boolean)
    TO uc_runtime, uc_auditor;
COMMIT;
