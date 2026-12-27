"""Fabrique une base d'essai locale qui ressemble à un projet Supabase : comptes, rôles, famille de démo, puis tout schema.sql.

Vrai PostgreSQL, données fictives, jamais la vraie base. Aucun droit n'est donné d'office (leçon de la 0.37.1).
Usage : python3 tests/base_essai.py <base d'essai> [jusqu'à quel bloc, ex. v0.37.1]     (PGHOST, PGPORT, PGUSER comme pour psql)
La base est effacée puis refaite : son nom doit commencer par « essai ».
"""
import json
import os
import re
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
AVANT = r"""
do $$ declare r text; begin
 foreach r in array array['anon','authenticated','service_role'] loop
  if not exists (select 1 from pg_roles where rolname=r) then execute format('create role %I nologin', r); end if; end loop;
end $$;
alter role service_role bypassrls;
create schema auth;
create table auth.users (id uuid primary key default gen_random_uuid(), email text unique, is_anonymous boolean default false,
 raw_user_meta_data jsonb, created_at timestamptz default now());
create table auth.sessions (id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users (id) on delete cascade);
create function auth.jwt() returns jsonb language sql stable as $$ select coalesce(nullif(current_setting('request.jwt.claims', true), ''), '{}')::jsonb $$;
create function auth.uid() returns uuid language sql stable as $$ select nullif(auth.jwt() ->> 'sub', '')::uuid $$;
create function auth.role() returns text language sql stable as $$ select auth.jwt() ->> 'role' $$;
grant usage on schema auth to anon, authenticated, service_role;
grant execute on all functions in schema auth to anon, authenticated, service_role;
grant usage on schema public to anon, authenticated, service_role;
create publication supabase_realtime;
insert into auth.users (id, email) values ('11111111-1111-1111-1111-111111111111', 'famille-un@famille.com');
"""


def lit(v):
    return "'" + (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)).replace("'", "''") + "'"


def psql(base, sql):
    r = subprocess.run(["psql", "-qAtX", "-v", "ON_ERROR_STOP=1", base], input=sql, capture_output=True, text=True)
    if r.returncode:
        sys.exit("Base d'essai : " + r.stderr.strip()[-600:])
    return r.stdout.strip()


def blocs():
    """schema.sql coupé à chaque « -- ==== v0.x.y » : [(version, texte)]."""
    t = open(os.path.join(RACINE, "supabase", "schema.sql"), encoding="utf-8").read()
    p = re.split(r"(?m)^(?=-- =+ v\d)", t)
    return [("v0", p[0])] + [(re.match(r"-- =+ (v[\d.]+)", x)[1], x) for x in p[1:]]


def demo():
    """La famille de démo dans les tables d'avant la 0.37 (une seule famille), avec plus de 2 500 coches."""
    d = json.load(open(os.path.join(RACINE, "site", "demo.json"), encoding="utf-8"))
    s = [f"insert into settings(key,value) values('famille',{lit(d['settings']['famille'])});"]
    s += [f"insert into plans(week_start,data) values({lit(p['week_start'])},{lit(p['data'])});" for p in d["plans"]]
    s += [f"insert into extras(child,due,subject,text,kind) values({lit(x['child'])},{lit(x['due'])},{lit(x.get('subject') or '')},{lit(x['text'])},{lit(x.get('kind') or 'dev')});" for x in d.get("extras", [])]
    s += ["insert into checks(id) select 'leo|2026-11-'||lpad((1+n%30)::text,2,'0')||'|dev|essai'||n from generate_series(1,2500) n;",
          "insert into sync_log(status,message,details) values('ok','Synchronisation réussie.','{}');"]
    return "\n".join(s)


def fabriquer(base, jusqua=None):
    if not re.match(r"^essai\w*$", base):
        sys.exit("Le nom de la base d'essai doit commencer par « essai ».")
    subprocess.run(["dropdb", "--if-exists", "--force", base], check=True, capture_output=True)
    subprocess.run(["createdb", base], check=True)
    psql(base, AVANT)
    rempli = False
    for v, t in blocs():
        if v == "v0.37.0" and not rempli:
            psql(base, demo())
            rempli = True
        psql(base, t)
        if v == jusqua:
            break


if __name__ == "__main__":
    fabriquer(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print("Base d'essai prête :", sys.argv[1])
