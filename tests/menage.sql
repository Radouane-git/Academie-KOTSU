-- Durées de conservation et départ d'une famille (0.42.0). Base d'essai toute neuve seulement, jamais la vraie base.
-- Usage : python3 tests/base_essai.py essai && psql -v ON_ERROR_STOP=1 essai -f tests/menage.sql
\set QUIET on
begin;
create function pg_temp.exige(ok boolean, quoi text) returns void language plpgsql as $$ begin if ok is not true then raise exception 'RATÉ : %', quoi; end if; end $$;
create function pg_temp.n(t text, w text default 'true') returns bigint language plpgsql as $$ declare x bigint; begin execute format('select count(*) from public.%I where %s', t, w) into x; return x; end $$;
grant execute on all functions in schema pg_temp to authenticated, anon, service_role;
select id as f1 from public.families where not demo \gset
select set_config('t.f1', :'f1', true), set_config('t.code', public.invite('Famille 2'), true) \g /dev/null
insert into auth.users(id,email,raw_user_meta_data) values('22222222-2222-2222-2222-222222222222','deux@test',jsonb_build_object('invitation',current_setting('t.code')));
insert into auth.users(id,email,raw_user_meta_data) values('22222222-2222-2222-2222-222222222223','deux-bis@test',jsonb_build_object('invitation',public.invite('Famille 2')));
insert into auth.sessions(user_id) select id from auth.users;
select id as f2 from public.families where name='Famille 2' \gset
select set_config('t.f2', :'f2', true) \g /dev/null
-- Une famille avec tout ce qu'une famille peut avoir, de part et d'autre de la limite (1er septembre 2027 pour un ménage d'août 2029)
do $$ declare f uuid; begin foreach f in array array[current_setting('t.f1'),current_setting('t.f2')]::uuid[] loop
 delete from checks where family_id=f; delete from plans where family_id=f; delete from extras where family_id=f; delete from sync_log where family_id=f;
 insert into plans(family_id,week_start,data) values(f,'2027-08-23','{}'),(f,'2027-08-30','{}'),(f,'2028-01-03','{}');                       -- 1 vieux ; le 30/08 est à cheval
 insert into extras(family_id,child,due,text) values(f,'leo','2027-08-31','vieux'),(f,'leo','2027-09-01','garde');
 insert into cancellations(family_id,child,date,subject) values(f,'leo','2027-08-31','x'),(f,'leo','2027-09-01','x');
 insert into checks(family_id,id,updated_at) values
  (f,'leo|2027-08-31|dev|a','2027-08-31'),(f,'leo|2027-06-01|r|t|maths','2027-06-01'),(f,'goal|abc|2027-05-31','2027-06-01'),(f,'alerte|zz1','2027-06-01'),   -- 4 vieilles
  (f,'leo|2027-09-01|dev|a','2027-09-01'),(f,'goal|abc|2027-09-06','2027-09-06'),(f,'alerte|zz2','2027-09-06'),
  (f,'ori|malo|2027-03-02|grue|bleu','2027-03-02'),(f,'chal|abc|leo','2027-03-02'),(f,'idea|abc','2027-03-02'),(f,'leo|sans-date|dev','2027-03-02');           -- souvenirs et inconnues
 insert into ideas(family_id,child,kind,title,date,created_at) values(f,'leo','mission-dev','vieille','2027-05-01','2027-05-01'),(f,'leo','mission-dev','garde','2027-10-01','2027-10-01'),
  (f,'leo','sortie','musée','2027-05-01','2027-05-01'),(f,'leo','mission-lec','sans date',null,'2027-05-01');
 insert into sync_log(family_id,ran_at,status) values(f,'2029-04-30','ok'),(f,'2029-05-20','ok'),(f,'2029-08-15','ok');
 insert into teacher_notes(family_id,child,date) values(f,'leo','2026-12-01'); insert into books(family_id,child,title,finished) values(f,'leo','x','2026-12-01');
 insert into stamps(family_id,child,title,date,created_at) values(f,'leo','x','2026-12-01','2026-12-01'); insert into sensei_messages(family_id,child,text,created_at) values(f,'leo','x','2026-12-01');
 insert into challenges(family_id,title,created_at) values(f,'x','2026-12-01'); insert into reading(family_id,child,title,created_at) values(f,'leo','x','2026-12-01');
 insert into tips(family_id,title,body,created_at) values(f,'x','x','2026-12-01'); insert into mfa_answers(family_id,question,answer) values(f,'q','r'); insert into private_kv(family_id,key,value) values(f,'k','1');
 insert into settings(family_id,key,value) values(f,'essai','1');
 insert into acceptations(family_id,user_id,version) select f,user_id,'2026-12-27' from family_members where family_id=f limit 1;
 insert into parent_codes(family_id,h,s) values(f,'h','s'); insert into parent_cles(cle_h,family_id,expire) values(f::text,f,'2099-01-01');
end loop; end $$;
-- 1. Avant le 1er août 2029, rien des années 2027 et suivantes ne bouge ; aujourd'hui, il n'y a rien à effacer du tout
do $$ declare r jsonb; begin
 r := public.menage('2026-12-27'); perform pg_temp.exige((r-'limite')=jsonb_build_object('plans',0,'extras',0,'cancellations',0,'checks',0,'missions_proposees',0,'sync_log',0,'familles',0), 'rien à effacer en décembre 2026 : '||r::text);
 r := public.menage('2029-05-01'); perform pg_temp.exige(r->>'limite'='2026-09-01' and (r->>'checks')::int=0 and (r->>'plans')::int=0, 'juillet et avant : on garde : '||r::text);
 perform pg_temp.exige((public.menage('2027-01-01')->>'limite')='2024-09-01' and (public.menage('2028-07-31')->>'limite')='2025-09-01' and (public.menage('2028-08-01')->>'limite')='2026-09-01','la limite avance le 1er août');
end $$;
-- 2. Août 2029
do $$ declare r jsonb := public.menage('2029-08-20'); k int; begin
 perform pg_temp.exige(r=jsonb_build_object('plans',2,'extras',2,'cancellations',2,'checks',8,'missions_proposees',4,'sync_log',2,'familles',0,'limite','2027-09-01'), 'comptes du ménage : '||r::text);
 perform pg_temp.exige(pg_temp.n('extras','text=''vieux''')=0 and pg_temp.n('extras','text=''garde''')=2 and pg_temp.n('plans','week_start=''2027-08-30''')=2, 'devoirs et semaines');
 perform pg_temp.exige(pg_temp.n('checks','id like ''ori|%''')=2 and pg_temp.n('checks','id like ''chal|%''')=2 and pg_temp.n('checks','id like ''idea|%''')=2 and pg_temp.n('checks','id like ''%sans-date%''')=2, 'pliages, défis, idées et coches sans date gardés');
 perform pg_temp.exige(pg_temp.n('teacher_notes')=2 and pg_temp.n('books')=2 and pg_temp.n('stamps')=2 and pg_temp.n('sensei_messages')=2 and pg_temp.n('challenges')=2 and pg_temp.n('reading')=2 and pg_temp.n('ideas','kind=''sortie''')>=2, 'souvenirs et retours gardés');
 r := public.menage('2029-08-21'); perform pg_temp.exige((r->>'checks')::int=0 and (r->>'plans')::int=0, 'relancé : plus rien à faire');
end $$;
-- 3. Qui a le droit : l'appli ne peut appeler ni le ménage, ni l'effacement d'une autre famille
set local role authenticated; set local request.jwt.claims='{"sub":"22222222-2222-2222-2222-222222222222","role":"authenticated"}';
do $$ declare s text; ok boolean; c text; t bigint := extract(epoch from now())::bigint; begin
 foreach s in array array['select public.menage()','select public.menage(''2040-01-01'')','select public.effacer_famille(''Famille 1'')','select public.depart(''Famille 1'',''2020-01-01'')',
   format('select public.oublier_famille(%L)',current_setting('t.f1')),format('select public.oublier_famille(%L)',current_setting('t.f2')),'update families set depart=''2020-01-01''','update families set ent=true'] loop
  begin execute s; ok:=true; exception when insufficient_privilege then ok:=false; end; perform pg_temp.exige(not ok, 'non bloqué : '||s);
 end loop;
 -- sans mot de passe retapé, trop vieux, autre méthode, jeton bizarre, connexion anonyme : refusé
 foreach c in array array['{}','{"amr":[]}','{"amr":"password"}',format('{"amr":[{"method":"password","timestamp":%s}]}',t-3600),format('{"amr":[{"method":"otp","timestamp":%s}]}',t),
   format('{"is_anonymous":true,"amr":[{"method":"password","timestamp":%s}]}',t)] loop
  perform set_config('request.jwt.claims',('{"sub":"22222222-2222-2222-2222-222222222222","role":"authenticated"}'::jsonb||c::jsonb)::text,true);
  begin perform public.effacer_ma_famille(); ok:=true; exception when raise_exception then ok:=false; end; perform pg_temp.exige(not ok, 'effacement accepté avec '||c);
 end loop;
 perform pg_temp.exige(public.famille_existe(current_setting('t.f2')::uuid), 'la famille existe encore');
 -- mot de passe retapé à l'instant
 perform set_config('request.jwt.claims',format('{"sub":"22222222-2222-2222-2222-222222222222","role":"authenticated","amr":[{"method":"password","timestamp":%s}]}',t),true);
 perform pg_temp.exige(public.effacer_ma_famille(), 'effacement refusé');
 perform pg_temp.exige(not public.famille_existe(current_setting('t.f2')::uuid) and (select count(*) from extras)=0, 'le même compte ne voit plus rien');
 begin insert into checks(id) values('x'); ok:=true; exception when others then ok:=false; end; perform pg_temp.exige(not ok, 'le compte effacé peut encore écrire');
end $$;
reset role;
-- 4. La famille 2 a disparu partout, avec ses deux comptes ; la 1 n'a rien perdu
do $$ declare t text; x bigint; begin
 for t in select table_name from information_schema.columns where table_schema='public' and column_name='family_id' loop
  execute format('select count(*) from public.%I where family_id=%L',t,current_setting('t.f2')) into x; perform pg_temp.exige(x=0,'il reste des lignes dans '||t);
  if t not in('invitations','family_members') then execute format('select count(*) from public.%I where family_id=%L',t,current_setting('t.f1')) into x; perform pg_temp.exige(x>0,'la famille 1 a perdu '||t); end if;
 end loop;
 perform pg_temp.exige((select count(*) from auth.users)=1 and (select count(*) from auth.sessions)=1,'comptes et connexions');
end $$;
-- 5. Départ : trois mois, puis tout ; annulable ; jamais la démo
select public.invite('Famille 3') \g /dev/null
do $$ declare ok boolean; begin
 perform pg_temp.exige(public.depart(' famille 3 ','2027-06-30')='Famille 3 : tout sera effacé le 30/09/2027','date annoncée');
 perform pg_temp.exige((public.menage('2027-09-29')->>'familles')='0','trop tôt');
 perform public.depart('Famille 3',null); perform pg_temp.exige((public.menage('2028-01-01')->>'familles')='0','départ annulé');
 perform public.depart('Famille 3','2027-06-30'); perform pg_temp.exige((public.menage('2027-09-30')->>'familles')='1' and pg_temp.n('families','name=''Famille 3''')=0,'effacée trois mois après');
 begin perform public.effacer_famille('Famille 0'); ok:=true; exception when raise_exception then ok:=false; end; perform pg_temp.exige(not ok,'la démo a été effacée');
 begin perform public.effacer_famille('Famille 99'); ok:=true; exception when raise_exception then ok:=false; end; perform pg_temp.exige(not ok,'famille inconnue');
 begin perform public.depart('Famille 0','2020-01-01'); ok:=true; exception when raise_exception then ok:=false; end; perform pg_temp.exige(not ok,'départ de la démo');
end $$;
-- 6. La famille du PC (EcoleDirecte) est marquée une fois ; si elle part, aucune autre ne la remplace
select public.invite('Famille 4') \g /dev/null
do $$ begin perform pg_temp.exige((select array_agg(name) from families where ent)=array['Famille 1'],'famille du PC');
 perform public.effacer_famille('Famille 1'); perform pg_temp.exige((select count(*) from families where ent)=0 and (select count(*) from auth.users)=0,'aucune ne la remplace'); end $$;
\echo MENAGE OK
rollback;
