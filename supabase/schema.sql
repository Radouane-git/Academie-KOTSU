-- Planning famille : schéma Supabase
-- À coller dans Supabase > SQL Editor > New query, puis « Run ».
-- Toutes les tables sont protégées : seul un utilisateur connecté (le compte famille)
-- peut lire ou écrire. Le programme de synchronisation utilise la clé « service_role »,
-- qui contourne ces règles et ne doit JAMAIS être mise dans le site.

create extension if not exists pgcrypto;

-- Réglages de la famille (enfants, activités, tâches récurrentes, corvées)
create table if not exists settings (
  key text primary key,
  value jsonb not null,
  updated_at timestamptz not null default now()
);

-- Une ligne par semaine de planning (l'historique est conservé)
create table if not exists plans (
  week_start date primary key,
  data jsonb not null,
  source text not null default 'auto',      -- 'auto' (régénérée) ou 'claude' / 'manuel' (verrouillée)
  updated_at timestamptz not null default now()
);

-- Cases cochées (partagées entre tous les appareils)
create table if not exists checks (
  id text primary key,
  done boolean not null default true,
  updated_at timestamptz not null default now()
);

-- Devoirs ajoutés à la main depuis la page (hors EcoleDirecte)
create table if not exists extras (
  id uuid primary key default gen_random_uuid(),
  child text not null,
  due date not null,
  subject text,
  text text not null,
  kind text not null default 'dev',          -- dev | app | rev | lec
  created_at timestamptz not null default now()
);

-- Journal des synchronisations (affiché dans la page)
create table if not exists sync_log (
  id bigint generated always as identity primary key,
  ran_at timestamptz not null default now(),
  status text not null,                       -- ok | mfa | error
  message text,
  details jsonb
);

-- Réponses à la question de sécurité EcoleDirecte, saisies depuis la page
create table if not exists mfa_answers (
  question text primary key,
  answer text not null,
  created_at timestamptz not null default now()
);

-- Stockage réservé au programme de synchro (jeton d'appareil EcoleDirecte…)
-- Aucune règle d'accès : invisible pour le site.
create table if not exists private_kv (
  key text primary key,
  value jsonb not null,
  updated_at timestamptz not null default now()
);

-- « famille » = utilisateur connecté avec e-mail + mot de passe (jamais une connexion anonyme)
create or replace function public.is_family() returns boolean
language sql stable as $$
  select auth.role() = 'authenticated'
     and coalesce((auth.jwt() ->> 'is_anonymous')::boolean, false) = false
$$;

alter table settings    enable row level security;
alter table plans       enable row level security;
alter table checks      enable row level security;
alter table extras      enable row level security;
alter table sync_log    enable row level security;
alter table mfa_answers enable row level security;
alter table private_kv  enable row level security;

drop policy if exists "famille lit settings" on settings;
create policy "famille lit settings" on settings for select to authenticated using (public.is_family());
drop policy if exists "famille modifie settings" on settings;
create policy "famille modifie settings" on settings for all to authenticated using (public.is_family()) with check (public.is_family());

drop policy if exists "famille plans" on plans;
create policy "famille plans" on plans for all to authenticated using (public.is_family()) with check (public.is_family());

drop policy if exists "famille checks" on checks;
create policy "famille checks" on checks for all to authenticated using (public.is_family()) with check (public.is_family());

drop policy if exists "famille extras" on extras;
create policy "famille extras" on extras for all to authenticated using (public.is_family()) with check (public.is_family());

drop policy if exists "famille lit sync_log" on sync_log;
create policy "famille lit sync_log" on sync_log for select to authenticated using (public.is_family());

drop policy if exists "famille mfa" on mfa_answers;
create policy "famille mfa" on mfa_answers for all to authenticated using (public.is_family()) with check (public.is_family());

-- Les coches apparaissent en direct sur les autres appareils
do $$ begin
  alter publication supabase_realtime add table checks;
exception when duplicate_object then null; end $$;

-- Droits d'accès aux tables (les nouveaux projets Supabase ne les donnent plus automatiquement).
-- Les règles RLS ci-dessus continuent de filtrer : seul le compte famille passe.
grant usage on schema public to authenticated, service_role;
grant select, insert, update, delete on settings, plans, checks, extras, mfa_answers to authenticated;
grant select on sync_log to authenticated;
grant all on all tables in schema public to service_role;
grant usage, select on all sequences in schema public to service_role;

-- v0.2.0 : idées de loisirs et de sorties (proposées par les parents)
create table if not exists ideas (
  id uuid primary key default gen_random_uuid(),
  child text not null,                 -- identifiant de l'enfant ou « tous »
  kind text not null default 'autre',  -- lecture | sortie | defi | echecs | sport | autre
  title text not null,
  detail text,
  link text,
  date date,
  time text,
  created_at timestamptz not null default now()
);
alter table ideas enable row level security;
drop policy if exists "famille ideas" on ideas;
create policy "famille ideas" on ideas for all to authenticated using (public.is_family()) with check (public.is_family());
grant select, insert, update, delete on ideas to authenticated;
grant all on ideas to service_role;

-- ============================================================ v0.3.0 : tampons de l'Académie et mot du sensei
create table if not exists public.stamps (
  id uuid primary key default gen_random_uuid(),
  child text not null,
  title text not null,
  note text,
  message text,
  date date default current_date,
  created_at timestamptz default now()
);
create table if not exists public.sensei_messages (
  id uuid primary key default gen_random_uuid(),
  child text not null,
  text text not null,
  created_at timestamptz default now()
);
alter table public.stamps enable row level security;
alter table public.sensei_messages enable row level security;
drop policy if exists "famille stamps" on public.stamps;
create policy "famille stamps" on public.stamps for all to authenticated using (public.is_family()) with check (public.is_family());
drop policy if exists "famille sensei" on public.sensei_messages;
create policy "famille sensei" on public.sensei_messages for all to authenticated using (public.is_family()) with check (public.is_family());
grant select, insert, update, delete on public.stamps, public.sensei_messages to authenticated;

-- ============================================================ v0.3.0 (suite) : bibliothèque des livres lus
create table if not exists public.books (
  id uuid primary key default gen_random_uuid(),
  child text not null,
  title text not null,
  author text,
  pages integer check (pages is null or pages between 1 and 5000),
  finished date default current_date,
  created_at timestamptz default now()
);
alter table public.books enable row level security;
drop policy if exists "famille books" on public.books;
create policy "famille books" on public.books for all to authenticated using (public.is_family()) with check (public.is_family());
grant select, insert, update, delete on public.books to authenticated;

-- ============================================================ v0.4.0 : cours annulés (prof absent)
create table if not exists public.cancellations (
  id uuid primary key default gen_random_uuid(),
  child text not null,
  date date not null,
  subject text not null,
  start text,
  reason text,
  created_at timestamptz default now()
);
alter table public.cancellations enable row level security;
drop policy if exists "famille cancellations" on public.cancellations;
create policy "famille cancellations" on public.cancellations for all to authenticated using (public.is_family()) with check (public.is_family());
grant select, insert, update, delete on public.cancellations to authenticated;

-- ============================================================ v0.9.0 : difficulté ressentie (1 à 5) sur les missions cochées
alter table public.checks add column if not exists difficulty smallint check (difficulty is null or difficulty between 1 and 5);

-- ============================================================ v0.10.0 : retours des professeurs
create table if not exists public.teacher_notes (
  id uuid primary key default gen_random_uuid(),
  child text not null,
  date date default current_date,
  source text,
  subject text,
  teacher text,
  tone text,
  original text,
  kid_strengths text,
  kid_expect text,
  kid_next text,
  goal text,
  goal_active boolean default true,
  shared boolean default false,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);
alter table public.teacher_notes enable row level security;
drop policy if exists "famille teacher_notes" on public.teacher_notes;
create policy "famille teacher_notes" on public.teacher_notes for all to authenticated using (public.is_family()) with check (public.is_family());
grant select, insert, update, delete on public.teacher_notes to authenticated;

-- ============================================================ v0.11.0 : idées proposées par les enfants + méthode de travail
alter table public.ideas add column if not exists status text default 'ok';
alter table public.ideas add column if not exists proposed_by text;
alter table public.checks add column if not exists method text;
alter table public.checks add column if not exists minutes smallint;

-- ============================================================ v0.12.0 : conseils de la famille (professeurs, livres)
create table if not exists public.tips (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  body text not null,
  source_type text default 'famille',
  source text,
  subject text,
  moments text default 'general',
  child text default 'tous',
  active boolean default true,
  created_at timestamptz default now()
);
alter table public.tips enable row level security;
drop policy if exists "famille tips" on public.tips;
create policy "famille tips" on public.tips for all to authenticated using (public.is_family()) with check (public.is_family());
grant select, insert, update, delete on public.tips to authenticated;

-- ============================================================ v0.18.0 : carnet et fiche de lecture
create table if not exists public.reading (
  id uuid primary key default gen_random_uuid(),
  child text not null,
  title text not null,
  author text,
  pages integer check (pages is null or pages between 1 and 5000),
  started date default current_date,
  notes jsonb default '{}'::jsonb,
  sheet jsonb default '{}'::jsonb,
  status text default 'en_cours',
  book_id uuid,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);
alter table public.reading enable row level security;
drop policy if exists "famille reading" on public.reading;
create policy "famille reading" on public.reading for all to authenticated using (public.is_family()) with check (public.is_family());
grant select, insert, update, delete on public.reading to authenticated;

-- ============================================================ v0.23.0 : défis d'équipe
-- Chaque enfant coche sa part dans la table checks (identifiant « chal|<id du défi>|<enfant> »).
create table if not exists public.challenges (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  detail text,
  due date,
  reward text,
  status text default 'en_cours',
  created_at timestamptz default now()
);
alter table public.challenges enable row level security;
drop policy if exists "famille challenges" on public.challenges;
create policy "famille challenges" on public.challenges for all to authenticated using (public.is_family()) with check (public.is_family());
grant select, insert, update, delete on public.challenges to authenticated;

-- ============================================================ v0.28.0 : contre-proposition du mentor sur une idée d'enfant
-- original : l'idée telle que l'enfant l'a proposée ({title, detail, date}), gardée quand un parent la modifie avant de la valider.
-- mentor_note : petit mot facultatif du parent qui accompagne sa version.
-- Les alertes « À vérifier » traitées n'ont pas besoin de bloc : elles sont retenues dans la table checks (« alerte|… »).
alter table public.ideas add column if not exists original jsonb;
alter table public.ideas add column if not exists mentor_note text;

-- ============================================================ v0.37.0 : une base commune, cloisonnée par famille
-- Modèle :  families (1) ──< family_members >── (1) auth.users        une famille, un ou plusieurs comptes ; un compte = une seule famille
--           families (1) ──< toutes les tables de données (family_id, clé étrangère, obligatoire)
-- Ce bloc peut être relancé sans risque. Il n'efface et ne réécrit aucune donnée : il ajoute « à quelle famille » à chaque ligne.
-- Au premier lancement, tout ce qui existe déjà est rattaché à la première famille.
begin;

create table if not exists public.families (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(trim(name)) > 0),   -- repère interne (« Famille 1 »), jamais affiché à une autre famille
  demo boolean not null default false,                 -- famille fictive : la synchro la remplit toute seule
  created_at timestamptz not null default now()
);
create unique index if not exists families_name_idx on public.families (lower(name));
create table if not exists public.family_members (
  user_id uuid primary key references auth.users (id) on delete cascade,          -- clé primaire : un compte n'a qu'une famille
  family_id uuid not null references public.families (id) on delete cascade,
  created_at timestamptz not null default now()
);
create index if not exists family_members_family_idx on public.family_members (family_id);

-- La famille du compte connecté (vide pour une connexion anonyme, un compte sans famille ou la clé de la synchro)
create or replace function public.current_family() returns uuid
language sql stable security definer set search_path = '' as $$
  select m.family_id from public.family_members m
  where m.user_id = auth.uid()
    and coalesce((auth.jwt() ->> 'is_anonymous')::boolean, false) = false
$$;
revoke all on function public.current_family() from public, anon;
grant execute on function public.current_family() to authenticated, service_role;

-- Première fois seulement : la famille qui existe déjà devient la première, avec ses comptes
do $$
declare f uuid;
begin
  if not exists (select 1 from public.families) and exists (select 1 from public.settings) then
    insert into public.families (name) values ('Famille 1') returning id into f;
    insert into public.family_members (user_id, family_id)
      select u.id, f from auth.users u where coalesce(u.is_anonymous, false) = false;
  end if;
end $$;
-- Famille 0 : la famille de démonstration (données fictives), pour les essais et les présentations
insert into public.families (name, demo) select 'Famille 0', true where not exists (select 1 from public.families where demo);

-- Chaque table : colonne, rattachement de l'existant, clé étrangère, obligation, cloison
do $$
declare t text; f uuid; n bigint;
begin
  select id into f from public.families where not demo order by created_at, id limit 1;
  foreach t in array array['settings','plans','checks','extras','sync_log','mfa_answers','private_kv','ideas','stamps','sensei_messages',
                           'books','cancellations','teacher_notes','tips','reading','challenges'] loop
    if not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = t and column_name = 'family_id') then
      execute format('alter table public.%I add column family_id uuid', t);
      execute format('update public.%I set family_id = $1', t) using f;
      execute format('select count(*) from public.%I where family_id is null', t) into n;
      if n > 0 then raise exception 'Table % : % ligne(s) sans famille, rien n''est changé', t, n; end if;
      execute format('alter table public.%I alter column family_id set not null, alter column family_id set default public.current_family(),
                      add constraint %I foreign key (family_id) references public.families (id) on delete cascade', t, t || '_family_fk');
    end if;
    -- « restrictive » : s'ajoute à toutes les autres règles. Même si une ancienne règle plus large revenait, la cloison tient.
    execute format('alter table public.%I enable row level security', t);
    execute format('drop policy if exists "cloison famille" on public.%I', t);
    execute format('create policy "cloison famille" on public.%I as restrictive for all to authenticated
                    using (family_id = (select public.current_family())) with check (family_id = (select public.current_family()))', t);
  end loop;
end $$;

-- Tables dont l'identifiant est un mot ou une date : deux familles peuvent avoir le même, la famille entre donc dans la clé
do $$
declare r record;
begin
  for r in select * from (values ('settings','key'),('plans','week_start'),('checks','id'),('mfa_answers','question'),('private_kv','key')) v(t, k) loop
    if (select array_length(conkey, 1) from pg_constraint where conrelid = ('public.' || r.t)::regclass and contype = 'p') = 1 then
      execute format('alter table public.%I drop constraint %I, add primary key (family_id, %I)', r.t, r.t || '_pkey', r.k);
    end if;
  end loop;
end $$;

-- Les autres gardent leur identifiant unique ; un index par famille évite de relire toute la base
create index if not exists extras_family_idx          on public.extras (family_id, due);
create index if not exists sync_log_family_idx        on public.sync_log (family_id, ran_at desc);
create index if not exists ideas_family_idx           on public.ideas (family_id, created_at);
create index if not exists stamps_family_idx          on public.stamps (family_id, created_at);
create index if not exists sensei_messages_family_idx on public.sensei_messages (family_id, created_at);
create index if not exists books_family_idx           on public.books (family_id, finished desc);
create index if not exists cancellations_family_idx   on public.cancellations (family_id, date);
create index if not exists teacher_notes_family_idx   on public.teacher_notes (family_id, date desc);
create index if not exists tips_family_idx            on public.tips (family_id, created_at desc);
create index if not exists reading_family_idx         on public.reading (family_id, created_at desc);
create index if not exists challenges_family_idx      on public.challenges (family_id, created_at desc);

-- Une famille voit sa propre fiche, rien d'autre ; personne ne peut changer de famille depuis le site
alter table public.families enable row level security;
alter table public.family_members enable row level security;
drop policy if exists "sa famille" on public.families;
create policy "sa famille" on public.families for select to authenticated using (id = (select public.current_family()));
revoke all on public.families, public.family_members from anon, authenticated;
grant select on public.families to authenticated;
grant all on public.families, public.family_members to service_role;

-- Direct : les effacements ne passent pas par les règles d'accès, ils seraient envoyés à toutes les familles.
-- On ne diffuse donc que les ajouts ; une mission décochée arrive sur les autres appareils en une minute au plus.
alter publication supabase_realtime set (publish = 'insert, update');

-- ---- Créer un compte : seulement avec un code d'invitation, valable 14 jours et une seule fois ----
-- La personne choisit elle-même son identifiant et son mot de passe ; le code dit dans quelle famille elle entre.
-- La base ne garde que l'empreinte du code. Vérifié ici, dans la création du compte : impossible à contourner depuis le site.
create table if not exists public.invitations (
  code_hash text primary key,
  family_id uuid not null references public.families (id) on delete cascade,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default now() + interval '14 days',
  used_at timestamptz,
  used_by uuid references auth.users (id) on delete set null
);
create index if not exists invitations_family_idx on public.invitations (family_id);
alter table public.invitations enable row level security;
revoke all on public.invitations from anon, authenticated;

create or replace function public.code_hash(p_code text) returns text
language sql immutable set search_path = '' as $$
  select encode(sha256(convert_to(upper(regexp_replace(coalesce(p_code, ''), '[^0-9A-Za-z]', '', 'g')), 'UTF8')), 'hex')
$$;

-- Inviter (SQL Editor seulement) :  select public.invite('Famille 2');   crée la famille si elle n'existe pas, et rend le code à lui donner
create or replace function public.invite(p_name text) returns text
language plpgsql security definer set search_path = '' as $$
declare f uuid; c text := upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 12));
begin
  select id into f from public.families where lower(name) = lower(trim(p_name));
  if f is null then insert into public.families (name) values (trim(p_name)) returning id into f; end if;
  insert into public.invitations (code_hash, family_id) values (public.code_hash(c), f);
  return substr(c, 1, 4) || '-' || substr(c, 5, 4) || '-' || substr(c, 9, 4);
end $$;

create or replace function public.new_account() returns trigger
language plpgsql security definer set search_path = '' as $$
declare f uuid;
begin
  update public.invitations set used_at = now(), used_by = new.id
    where code_hash = public.code_hash(new.raw_user_meta_data ->> 'invitation') and used_at is null and expires_at > now()
    returning family_id into f;
  if f is null then raise exception 'Code d''invitation absent, faux, expiré ou déjà utilisé.'; end if;
  insert into public.family_members (user_id, family_id) values (new.id, f);
  return new;
end $$;
drop trigger if exists new_account on auth.users;
create trigger new_account after insert on auth.users for each row execute function public.new_account();
revoke all on function public.code_hash(text), public.invite(text), public.new_account() from public, anon, authenticated, service_role;

notify pgrst, 'reload schema';
commit;

-- ============================================================ v0.37.1 : la synchro a accès à toutes les tables
-- Les nouveaux projets Supabase ne donnent aucun droit d'office : la clé de la synchro ne pouvait pas lire ni écrire
-- les tables ajoutées après la v0.2.0 (d'où « Synchro en échec » pour la famille 0). Rien ne change pour les familles.
grant all on all tables in schema public to service_role;
alter default privileges in schema public grant all on tables to service_role;
-- Famille 0 : on retire ce que l'essai interrompu avait commencé à écrire (données fictives), la synchro refera tout
delete from public.extras x using public.families f where f.id = x.family_id and f.demo
  and not exists (select 1 from public.settings s where s.family_id = f.id and s.key = 'famille');
delete from public.ideas x using public.families f where f.id = x.family_id and f.demo
  and not exists (select 1 from public.settings s where s.family_id = f.id and s.key = 'famille');


-- ============================================================ v0.41.1 : la question de sécurité EcoleDirecte, réservée à la synchro
-- Avant : la question et la réponse (en clair) pouvaient être lues par tout appareil connecté de la famille. Le site n'en a pas besoin :
-- on répond dans la fenêtre « Synchro planning » du PC. Ce bloc peut être relancé sans risque ; il ne touche à aucun devoir ni planning.
begin;
-- 1. Le site ne peut plus ni lire ni écrire les réponses (la synchro passe par sa clé secrète, rien ne change pour elle)
drop policy if exists "famille mfa" on public.mfa_answers;
revoke all on public.mfa_answers from anon, authenticated;
-- 2. L'ancien journal, lui, reste lisible par la famille : on y efface la question et les réponses proposées (et rien d'autre)
update public.sync_log set details = details - 'question' - 'choices'
  where jsonb_typeof(details) = 'object' and details ?| array['question', 'choices'];
notify pgrst, 'reload schema';
commit;
-- Les réponses déjà gardées sont effacées par la synchro elle-même, dès que le PC est reconnu sans question (0.41.1).


-- ============================================================ v0.42.0 : durées de conservation et départ d'une famille
-- Ce bloc n'efface rien quand on le lance : il ajoute deux colonnes et des fonctions. Il peut être relancé sans risque.
--   menage()              appelée par la synchro à chaque passage : efface ce qui a dépassé sa durée
--   effacer_ma_famille()  appelée par l'appli (Paramètres → Vos données), juste après avoir retapé le mot de passe
--   effacer_famille(nom)  et  depart(nom, date) : pour la personne qui gère l'Académie, ici dans le SQL Editor seulement
begin;

-- ent : la famille dont ce PC a les identifiants EcoleDirecte. Écrit une fois pour toutes : si elle s'en va, ses identifiants ne servent
-- jamais à la suivante. depart : jour du départ ; trois mois après, tout est effacé.
do $$ begin
  if not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'families' and column_name = 'ent') then
    alter table public.families add column ent boolean not null default false;
    update public.families set ent = true where id = (select id from public.families where not demo order by created_at, id limit 1);
  end if;
end $$;
alter table public.families add column if not exists depart date;

-- Effacer une famille : ses comptes de connexion, puis elle ; toutes ses données partent avec elle (clés étrangères « on delete cascade »)
create or replace function public.oublier_famille(p_id uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if p_id is null or exists (select 1 from public.families where id = p_id and demo) then
    raise exception 'La famille de démonstration ne s''efface pas.';
  end if;
  delete from auth.users u using public.family_members m where m.family_id = p_id and u.id = m.user_id;
  delete from public.families where id = p_id;
end $$;

-- Depuis l'appli : sa propre famille, et seulement si le mot de passe vient d'être retapé (10 minutes). Vérifié ici, pas dans l'appli.
create or replace function public.effacer_ma_famille() returns boolean
language plpgsql security definer set search_path = '' as $$
declare f uuid := public.current_family(); a jsonb := auth.jwt() -> 'amr';
begin
  if f is null then raise exception 'Ce compte n''a pas de famille.'; end if;
  if jsonb_typeof(a) is distinct from 'array' or not exists (
    select 1 from jsonb_array_elements(a) x
    where x ->> 'method' = 'password' and (x ->> 'timestamp')::bigint > extract(epoch from now()) - 600) then
    raise exception 'Mot de passe à retaper.';
  end if;
  perform public.oublier_famille(f);
  return true;
end $$;

-- Un appareil resté chez une famille effacée le demande à l'ouverture, pour vider sa copie. Répond seulement oui ou non.
create or replace function public.famille_existe(f uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.families where id = f)
$$;

-- SQL Editor :  select public.effacer_famille('Famille 2');               tout de suite, sans retour possible
create or replace function public.effacer_famille(p_name text) returns text
language plpgsql security definer set search_path = '' as $$
declare f uuid;
begin
  select id into f from public.families where lower(name) = lower(trim(p_name));
  if f is null then raise exception 'Aucune famille ne s''appelle « % ».', p_name; end if;
  perform public.oublier_famille(f);
  return 'Effacée : ' || trim(p_name);
end $$;

-- SQL Editor :  select public.depart('Famille 2', '2027-06-30');          tout sera effacé trois mois après ; date vide (null) = annuler
create or replace function public.depart(p_name text, p_date date) returns text
language plpgsql security definer set search_path = '' as $$
declare n text;
begin
  update public.families set depart = p_date where lower(name) = lower(trim(p_name)) and not demo returning name into n;
  if n is null then raise exception 'Aucune famille ne s''appelle « % ».', p_name; end if;
  return case when p_date is null then n || ' : départ annulé, rien ne sera effacé'
    else n || ' : tout sera effacé le ' || to_char(p_date + interval '3 months', 'DD/MM/YYYY') end;
end $$;

-- Le ménage. Année scolaire en cours et précédente gardées, le reste effacé à partir du 1er août : le 1er août 2029, ce qui date
-- d'avant le 1er septembre 2027. Jamais touchés ici : retours de professeurs, livres, sceaux, messages, défis, idées, pliages d'origami.
create or replace function public.menage(p_jour date default current_date) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  annee int := extract(year from p_jour)::int - case when extract(month from p_jour) >= 8 then 0 else 1 end;
  limite date := make_date(annee - 2, 9, 1);
  r jsonb := '{}'; n bigint; f uuid;
begin
  delete from public.plans where week_start + 6 < limite;                       -- une semaine à cheval sur la limite reste
  get diagnostics n = row_count; r := r || jsonb_build_object('plans', n);
  delete from public.extras where due < limite;
  get diagnostics n = row_count; r := r || jsonb_build_object('extras', n);
  delete from public.cancellations where date < limite;
  get diagnostics n = row_count; r := r || jsonb_build_object('cancellations', n);
  -- Coches : la date est écrite dans l'identifiant (« enfant|date|… », objectif « goal|retour|lundi »). Une coche sans date reste,
  -- comme les pliages (« ori|… ») et les défis (« chal|… »), qui sont des souvenirs. Alerte traitée : date de la coche.
  delete from public.checks where
    (id ~ '^[^|]+\|\d{4}-\d{2}-\d{2}\|' and split_part(id, '|', 1) not in ('ori', 'chal', 'idea', 'goal') and split_part(id, '|', 2) < limite::text)
    or (id ~ '^goal\|[^|]+\|\d{4}-\d{2}-\d{2}$' and split_part(id, '|', 3) < limite::text)
    or (id like 'alerte|%' and updated_at < limite);
  get diagnostics n = row_count; r := r || jsonb_build_object('checks', n);
  -- Missions proposées par un enfant : comme les devoirs. Les idées de loisirs restent.
  delete from public.ideas where kind like 'mission-%' and coalesce(date, created_at::date) < limite;
  get diagnostics n = row_count; r := r || jsonb_build_object('missions_proposees', n);
  delete from public.sync_log where ran_at < p_jour - interval '3 months';
  get diagnostics n = row_count; r := r || jsonb_build_object('sync_log', n);
  n := 0;
  for f in select id from public.families where not demo and depart + interval '3 months' <= p_jour loop
    perform public.oublier_famille(f); n := n + 1;
  end loop;
  return r || jsonb_build_object('familles', n, 'limite', limite);
end $$;

-- Qui peut appeler quoi : l'appli, ses deux fonctions ; la synchro, le ménage ; le reste, le SQL Editor seulement
revoke all on function public.oublier_famille(uuid), public.effacer_ma_famille(), public.famille_existe(uuid), public.effacer_famille(text),
  public.depart(text, date), public.menage(date) from public, anon, authenticated, service_role;
grant execute on function public.effacer_ma_famille() to authenticated;
grant execute on function public.famille_existe(uuid) to anon, authenticated;
grant execute on function public.menage(date) to service_role;

notify pgrst, 'reload schema';
commit;


-- ============================================================ v0.43.0 : le code parent vérifié par la base, les retours privés gardés par elle
-- Avant : les retours « privés » et les messages d'origine des professeurs étaient envoyés à tous les appareils, puis cachés à l'écran ; et l'empreinte
-- du code parent était lisible par tous. Maintenant, la base compte les essais, et ne donne ces textes qu'à un appareil où le code a été tapé.
-- À lancer APRÈS avoir rouvert l'appli (0.43.0) partout. Aucun retour n'est modifié ; le code parent reste le même ; il est à retaper une fois par appareil.
begin;

-- L'empreinte du code (h = sha256 de « s:code », comme avant), le nombre d'essais ratés, et l'attente imposée
create table if not exists public.parent_codes (
  family_id uuid primary key default public.current_family() references public.families (id) on delete cascade,
  h text not null,
  s text not null,
  essais int not null default 0,
  attendre timestamptz,
  created_at timestamptz not null default now()
);
-- Une clé par appareil déverrouillé ; la base n'en garde que l'empreinte
create table if not exists public.parent_cles (
  cle_h text primary key,
  family_id uuid not null default public.current_family() references public.families (id) on delete cascade,
  expire timestamptz not null,
  created_at timestamptz not null default now()
);
create index if not exists parent_cles_family_idx on public.parent_cles (family_id);
do $$ declare t text; begin
  foreach t in array array['parent_codes', 'parent_cles'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('drop policy if exists "cloison famille" on public.%I', t);
    execute format('create policy "cloison famille" on public.%I as restrictive for all to authenticated
                    using (family_id = (select public.current_family())) with check (family_id = (select public.current_family()))', t);
  end loop;
end $$;
revoke all on public.parent_codes, public.parent_cles from anon, authenticated;

-- Le code actuel passe à l'abri. Dans les réglages, il ne reste qu'un repère : un appareil pas encore à jour garde l'espace Parents fermé.
insert into public.parent_codes (family_id, h, s)
  select family_id, value ->> 'h', value ->> 's' from public.settings
  where key = 'parent_lock' and length(value ->> 'h') = 64 and value ->> 's' is not null
  on conflict (family_id) do nothing;
update public.settings set value = '{"h": "dans la base", "s": "-"}' where key = 'parent_lock' and length(value ->> 'h') = 64;

create or replace function public.empreinte(t text) returns text
language sql immutable set search_path = '' as $$ select encode(sha256(convert_to(t, 'UTF8')), 'hex') $$;

-- Cet appareil a-t-il le droit de voir ce qui est privé ? Oui sans code parent, ou avec une clé valable de cette famille.
create or replace function public.parents_ouvert(p_cle text) returns boolean
language sql stable security definer set search_path = '' as $$
  select public.current_family() is not null and (
    not exists (select 1 from public.parent_codes where family_id = public.current_family())
    or exists (select 1 from public.parent_cles where family_id = public.current_family() and cle_h = public.empreinte(p_cle) and expire > now()))
$$;
create or replace function public.exige_parents(p_cle text) returns uuid
language plpgsql stable security definer set search_path = '' as $$
begin
  if not coalesce(public.parents_ouvert(p_cle), false) then raise exception 'Code parent à retaper.'; end if;
  return public.current_family();
end $$;
create or replace function public.nouvelle_cle(f uuid, p_garder boolean) returns text
language plpgsql security definer set search_path = '' as $$
declare c text := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
begin
  delete from public.parent_cles where family_id = f and expire <= now();
  insert into public.parent_cles (cle_h, family_id, expire)
    values (public.empreinte(c), f, now() + case when p_garder then interval '1 year' else interval '1 day' end);
  return c;
end $$;

-- Taper le code. Cinq essais ratés : 30 secondes d'attente ; dix : 5 minutes ; ensuite une heure tous les cinq essais. Compté ici, pour toute la famille.
create or replace function public.code_ouvrir(p_code text, p_garder boolean default false) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare f uuid := public.current_family(); c public.parent_codes; n int; a timestamptz;
begin
  if f is null then raise exception 'Ce compte n''a pas de famille.'; end if;
  select * into c from public.parent_codes where family_id = f for update;
  if not found then return jsonb_build_object('ok', true, 'code', false); end if;
  if c.attendre > now() then return jsonb_build_object('ok', false, 'attendre', ceil(extract(epoch from c.attendre - now()))); end if;
  if public.empreinte(c.s || ':' || coalesce(p_code, '')) = c.h then
    update public.parent_codes set essais = 0, attendre = null where family_id = f;
    return jsonb_build_object('ok', true, 'code', true, 'cle', public.nouvelle_cle(f, coalesce(p_garder, false)));
  end if;
  n := c.essais + 1;
  a := case when n % 5 <> 0 then null when n >= 15 then now() + interval '1 hour' when n >= 10 then now() + interval '5 minutes' else now() + interval '30 seconds' end;
  update public.parent_codes set essais = n, attendre = a where family_id = f;
  return jsonb_build_object('ok', false, 'attendre', coalesce(ceil(extract(epoch from a - now())), 0));
end $$;

-- Créer ou changer le code : les autres appareils devront taper le nouveau
create or replace function public.code_changer(p_cle text, p_code text, p_garder boolean default false) returns text
language plpgsql security definer set search_path = '' as $$
declare f uuid := public.exige_parents(p_cle); sel text := replace(gen_random_uuid()::text, '-', '');
begin
  if coalesce(p_code, '') !~ '^[0-9]{4,8}$' then raise exception 'Le code doit faire 4 à 8 chiffres.'; end if;
  insert into public.parent_codes (family_id, h, s) values (f, public.empreinte(sel || ':' || p_code), sel)
    on conflict (family_id) do update set h = excluded.h, s = excluded.s, essais = 0, attendre = null, created_at = now();
  delete from public.parent_cles where family_id = f;
  return public.nouvelle_cle(f, coalesce(p_garder, false));
end $$;
create or replace function public.code_retirer(p_cle text) returns boolean
language plpgsql security definer set search_path = '' as $$
declare f uuid := public.exige_parents(p_cle);
begin
  delete from public.parent_codes where family_id = f;
  delete from public.parent_cles where family_id = f;
  delete from public.settings where family_id = f and key = 'parent_lock';
  return true;
end $$;
create or replace function public.code_fermer(p_cle text) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  delete from public.parent_cles where family_id = public.current_family() and cle_h = public.empreinte(p_cle);
  return true;
end $$;
-- Code oublié, SQL Editor :  select public.code_oublie('Famille 1');     la famille en crée ensuite un nouveau dans Paramètres
create or replace function public.code_oublie(p_name text) returns text
language plpgsql security definer set search_path = '' as $$
declare f uuid;
begin
  select id into f from public.families where lower(name) = lower(trim(p_name));
  if f is null then raise exception 'Aucune famille ne s''appelle « % ».', p_name; end if;
  delete from public.parent_codes where family_id = f;
  delete from public.parent_cles where family_id = f;
  delete from public.settings where family_id = f and key = 'parent_lock';
  return 'Code retiré : ' || trim(p_name);
end $$;

-- Lire : tout si l'appareil est déverrouillé, sinon seulement ce qui est montré à l'enfant, sans le message d'origine
create or replace function public.parents_lire(p_cle text default null) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare f uuid := public.current_family(); o boolean := coalesce(public.parents_ouvert(p_cle), false);
begin
  return jsonb_build_object('code', exists (select 1 from public.parent_codes where family_id = f), 'ouvert', o,
    'retours', coalesce((select jsonb_agg(case when o then to_jsonb(n) - 'family_id' else to_jsonb(n) - 'family_id' - 'original' end order by n.date desc, n.created_at desc)
      from public.teacher_notes n where n.family_id = f and (o or n.shared)), '[]'));
end $$;
-- Écrire : un retour nouveau, modifié (seuls les champs envoyés changent), ou une sauvegarde remise
create or replace function public.retours_ecrire(p_cle text, p_lignes jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare f uuid := public.exige_parents(p_cle); e jsonb; r public.teacher_notes; out jsonb := '[]';
begin
  for e in select x - 'family_id' from jsonb_array_elements(p_lignes) x loop
    select * into r from public.teacher_notes where family_id = f and id = nullif(e ->> 'id', '')::uuid;
    if found then
      r := jsonb_populate_record(r, e);
      update public.teacher_notes set child = r.child, date = r.date, source = r.source, subject = r.subject, teacher = r.teacher, tone = r.tone,
        original = r.original, kid_strengths = r.kid_strengths, kid_expect = r.kid_expect, kid_next = r.kid_next, goal = r.goal,
        goal_active = r.goal_active, shared = r.shared, created_at = r.created_at, updated_at = r.updated_at
        where family_id = f and id = r.id;
    else
      r := jsonb_populate_record(null::public.teacher_notes, jsonb_build_object('id', gen_random_uuid(), 'date', current_date, 'goal_active', true,
        'shared', false, 'created_at', now(), 'updated_at', now()) || jsonb_strip_nulls(e));
      r.family_id := f;
      insert into public.teacher_notes select r.*;
    end if;
    out := out || jsonb_build_array(to_jsonb(r) - 'family_id');
  end loop;
  return out;
end $$;
create or replace function public.retours_effacer(p_cle text, p_id uuid) returns boolean
language plpgsql security definer set search_path = '' as $$
declare f uuid := public.exige_parents(p_cle);
begin
  delete from public.teacher_notes where family_id = f and id = p_id;
  return true;
end $$;

-- Plus aucun accès direct aux retours depuis le site ; la synchro n'est pas concernée
drop policy if exists "famille teacher_notes" on public.teacher_notes;
revoke all on public.teacher_notes from anon, authenticated;
revoke all on function public.empreinte(text), public.parents_ouvert(text), public.exige_parents(text), public.nouvelle_cle(uuid, boolean), public.code_oublie(text),
  public.code_ouvrir(text, boolean), public.code_changer(text, text, boolean), public.code_retirer(text), public.code_fermer(text), public.parents_lire(text),
  public.retours_ecrire(text, jsonb), public.retours_effacer(text, uuid) from public, anon, authenticated, service_role;
grant execute on function public.code_ouvrir(text, boolean), public.code_changer(text, text, boolean), public.code_retirer(text), public.code_fermer(text),
  public.parents_lire(text), public.retours_ecrire(text, jsonb), public.retours_effacer(text, uuid) to authenticated;

notify pgrst, 'reload schema';
commit;


-- ============================================================ v0.45.0 : conditions acceptées, qui tient l'Académie, et synchro surveillée
-- Ce bloc ajoute deux tables et des fonctions ; il ne modifie aucune donnée et peut être relancé sans risque.
begin;

-- Quelle version des conditions a été acceptée, par quel compte, et quand. Écrit une fois : le site ne peut ni changer ni effacer une ligne,
-- ni choisir la date. Tout part avec la famille.
create table if not exists public.acceptations (
  family_id uuid not null default public.current_family() references public.families (id) on delete cascade,
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  version date not null,
  at timestamptz not null default now(),
  primary key (user_id, version)
);
create index if not exists acceptations_family_idx on public.acceptations (family_id);
alter table public.acceptations enable row level security;
drop policy if exists "cloison famille" on public.acceptations;
create policy "cloison famille" on public.acceptations as restrictive for all to authenticated
  using (family_id = (select public.current_family())) with check (family_id = (select public.current_family()));
drop policy if exists "famille acceptations" on public.acceptations;
create policy "famille acceptations" on public.acceptations for all to authenticated
  using (true) with check (user_id = (select auth.uid()));
revoke all on public.acceptations from anon, authenticated;
grant select on public.acceptations to authenticated;
grant insert (version) on public.acceptations to authenticated;
grant all on public.acceptations to service_role;

-- Qui tient l'Académie : une seule ligne, remplie ici et jamais dans le code (dépôt public). Le site ne lit pas la table, seulement editeur().
create table if not exists public.editeur (
  seul boolean primary key default true check (seul),
  nom text,
  contact text,
  updated_at timestamptz not null default now()
);
alter table public.editeur enable row level security;
revoke all on public.editeur from anon, authenticated;

-- SQL Editor :  select public.editeur_regler('Prénom Nom', 'adresse e-mail de contact');          à relancer pour corriger
create or replace function public.editeur_regler(p_nom text, p_contact text) returns text
language plpgsql security definer set search_path = '' as $$
begin
  if coalesce(trim(p_contact), '') <> '' and trim(p_contact) !~ '^[^@\s<>"]+@[^@\s<>"]+\.[^@\s<>"]+$' then
    raise exception 'L''adresse e-mail « % » semble fausse.', p_contact;
  end if;
  insert into public.editeur (nom, contact) values (nullif(trim(p_nom), ''), nullif(trim(p_contact), ''))
    on conflict (seul) do update set nom = excluded.nom, contact = excluded.contact, updated_at = now();
  return 'Enregistré. Le nom est montré aux familles seulement ; l''adresse e-mail, à tout visiteur.';
end $$;

-- Tout visiteur : l'adresse de contact. Le nom : une famille connectée, ou une personne qui a un code d'invitation encore valable.
create or replace function public.editeur(p_code text default null) returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_strip_nulls(jsonb_build_object('contact', e.contact, 'nom',
    case when public.current_family() is not null
           or exists (select 1 from public.invitations i where i.code_hash = public.code_hash(p_code) and i.used_at is null and i.expires_at > now())
         then e.nom end))
  from public.editeur e
$$;
revoke all on function public.editeur_regler(text, text), public.editeur(text) from public, anon, authenticated, service_role;
grant execute on function public.editeur(text) to anon, authenticated;

-- Création du compte : comme avant (v0.37.0), et la version des conditions cochée sur l'écran est gardée avec le compte.
-- Une appli pas encore à jour ne l'envoie pas : le compte se crée quand même, et l'accord est demandé dans l'espace Parents.
create or replace function public.new_account() returns trigger
language plpgsql security definer set search_path = '' as $$
declare f uuid; v date;
begin
  update public.invitations set used_at = now(), used_by = new.id
    where code_hash = public.code_hash(new.raw_user_meta_data ->> 'invitation') and used_at is null and expires_at > now()
    returning family_id into f;
  if f is null then raise exception 'Code d''invitation absent, faux, expiré ou déjà utilisé.'; end if;
  insert into public.family_members (user_id, family_id) values (new.id, f);
  begin
    v := (new.raw_user_meta_data ->> 'conditions')::date;
  exception when others then v := null;
  end;
  if v is not null then insert into public.acceptations (family_id, user_id, version) values (f, new.id, v); end if;
  return new;
end $$;
revoke all on function public.new_account() from public, anon, authenticated, service_role;

-- Chaque soir, GitHub demande si la synchro marche (.github/workflows/veille.yml) et envoie un e-mail si ce n'est pas le cas. Il n'a que la
-- clé publique du site : cette fonction répond deux choses seulement, sans famille, sans message ni devoir.
--   etat   : ok, mfa ou error, au dernier passage        heures : temps écoulé depuis la dernière synchro réussie (vide : jamais)
create or replace function public.etat_synchro() returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object(
    'etat', (select l.status from public.sync_log l join public.families f on f.id = l.family_id where f.ent and not f.demo order by l.ran_at desc limit 1),
    'heures', (select floor(extract(epoch from now() - max(l.ran_at)) / 3600) from public.sync_log l join public.families f on f.id = l.family_id
               where f.ent and not f.demo and l.status = 'ok'))
$$;
revoke all on function public.etat_synchro() from public, anon, authenticated, service_role;
grant execute on function public.etat_synchro() to anon, authenticated;

notify pgrst, 'reload schema';
commit;


-- ============================================================ v0.52.0 : carnet de vocabulaire
-- Un mot ou une expression par ligne. La définition peut être écrite plus tard. Tout part avec la famille.
begin;

create table if not exists public.vocab (
  id uuid primary key default gen_random_uuid(),
  family_id uuid not null default public.current_family() references public.families (id) on delete cascade,
  child text not null,
  word text not null check (char_length(btrim(word)) between 1 and 120),
  definition text check (char_length(definition) <= 600),
  source text check (char_length(source) <= 200),      -- le livre, ou l'endroit où le mot a été lu
  page text check (char_length(page) <= 20),
  sentence text check (char_length(sentence) <= 600),  -- la phrase inventée par l'enfant
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists vocab_family_idx on public.vocab (family_id, child);
alter table public.vocab enable row level security;
drop policy if exists "cloison famille" on public.vocab;
create policy "cloison famille" on public.vocab as restrictive for all to authenticated
  using (family_id = (select public.current_family())) with check (family_id = (select public.current_family()));
drop policy if exists "famille vocab" on public.vocab;
create policy "famille vocab" on public.vocab for all to authenticated using (public.is_family()) with check (public.is_family());
revoke all on public.vocab from anon, authenticated;
grant select, insert, update, delete on public.vocab to authenticated;
grant all on public.vocab to service_role;

notify pgrst, 'reload schema';
commit;
