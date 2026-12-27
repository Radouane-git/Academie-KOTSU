-- Code parent vérifié par la base et retours privés (0.43.0). Base d'essai seulement, arrêtée juste avant le bloc :
-- python3 tests/base_essai.py essai v0.42.0 && psql -v ON_ERROR_STOP=1 essai -f tests/code_parent.sql
\set QUIET on
create function pg_temp.exige(ok boolean, quoi text) returns void language plpgsql as $$ begin if ok is not true then raise exception 'RATÉ : %', quoi; end if; end $$;
create function pg_temp.refuse(s text, motif text default '') returns void language plpgsql as $$ declare m text; begin begin execute s; exception when others then m := sqlerrm; end;
 if m is null then raise exception 'NON BLOQUÉ : %', s; end if; if position(motif in m)=0 then raise exception 'Mauvais refus pour % : %', s, m; end if; end $$;
grant execute on all functions in schema pg_temp to authenticated, anon;
-- Avant le bloc : la famille 1 a le code 4821 (comme l'appli l'écrivait), un retour privé et un montré ; la famille 2 n'a pas de code
select id as f1 from families where not demo \gset
select set_config('t.f1', :'f1', false), set_config('t.code', public.invite('Famille 2'), false) \g /dev/null
insert into auth.users(id,email,raw_user_meta_data) values('22222222-2222-2222-2222-222222222222','deux@test',jsonb_build_object('invitation',current_setting('t.code')));
select id as f2 from families where name='Famille 2' \gset
select set_config('t.f2', :'f2', false) \g /dev/null
insert into settings(family_id,key,value) values(:'f1','parent_lock',jsonb_build_object('h',encode(sha256('sel0:4821'),'hex'),'s','sel0','at','2026-11-25'));
insert into teacher_notes(id,family_id,child,original,kid_expect,shared,teacher) values
 ('aaaaaaaa-0000-0000-0000-000000000001',:'f1','leo','PRIVE-1','pour lui',false,'Mme S.'),('aaaaaaaa-0000-0000-0000-000000000002',:'f1','leo','PRIVE-2','montré',true,'Mme S.'),
 ('bbbbbbbb-0000-0000-0000-000000000001',:'f2','zoe','PRIVE-3','x',false,'M. V.');
\! awk '/v0.43.0 :/{f=1} f' supabase/schema.sql > /tmp/bloc_essai.sql
\set QUIET on
\i /tmp/bloc_essai.sql
\i /tmp/bloc_essai.sql
select pg_temp.exige((select count(*) from parent_codes)=1 and (select count(*) from teacher_notes)>=3 and (select value->>'h' from settings where key='parent_lock' and family_id=:'f1')='dans la base','reprise du code, bloc lancé deux fois') \g /dev/null
begin;
set local role authenticated; set local request.jwt.claims='{"sub":"11111111-1111-1111-1111-111111111111","role":"authenticated"}';
do $$ declare r jsonb; k text; k2 text; i int; s text; begin
 -- 1. Un appareil d'enfant, qui sait parler à la base : rien de privé, par aucun chemin
 r := parents_lire(); perform pg_temp.exige((r->>'code')::boolean and not (r->>'ouvert')::boolean and jsonb_array_length(r->'retours')=1 and r::text !~ 'PRIVE' and r::text ~ 'montré','lecture sans clé : '||r::text);
 r := parents_lire('nimporte'); perform pg_temp.exige(r::text !~ 'PRIVE','fausse clé');
 foreach s in array array['select * from teacher_notes','select original from teacher_notes','update teacher_notes set shared=true','delete from teacher_notes','insert into teacher_notes(child) values(''leo'')',
  'select * from parent_codes','select * from parent_cles','insert into parent_cles(cle_h,expire) values(''x'',''2099-01-01'')','delete from parent_codes','select nouvelle_cle(current_family(),true)','select code_oublie(''Famille 1'')','select empreinte(''x'')','select exige_parents(null)'] loop
  perform pg_temp.refuse(s,'permission denied'); end loop;
 perform pg_temp.refuse('select retours_ecrire(null,''[{"id":"aaaaaaaa-0000-0000-0000-000000000001","shared":true}]'')','à retaper');
 perform pg_temp.refuse('select retours_effacer(''x'',''aaaaaaaa-0000-0000-0000-000000000001'')','à retaper');
 perform pg_temp.refuse('select code_changer(null,''1111'')','à retaper'); perform pg_temp.refuse('select code_retirer(''x'')','à retaper');
 perform pg_temp.exige((select value::text from settings where key='parent_lock') !~ '[0-9a-f]{64}','empreinte encore lisible');
 -- 2. Le code d'avant marche toujours ; la clé ouvre tout, y compris les messages d'origine
 r := code_ouvrir('4821'); k := r->>'cle'; perform pg_temp.exige((r->>'ok')::boolean and length(k)=64,'bon code : '||r::text);
 r := parents_lire(k); perform pg_temp.exige((r->>'ouvert')::boolean and r::text ~ 'PRIVE-1' and r::text ~ 'PRIVE-2' and r::text !~ 'PRIVE-3' and r::text !~ 'family_id','lecture avec la clé');
 -- 3. Écrire : modifier sans perdre ce qui n'est pas envoyé, vider un champ, ajouter, effacer
 r := retours_ecrire(k,'[{"id":"aaaaaaaa-0000-0000-0000-000000000001","kid_expect":null,"goal":"but","family_id":"00000000-0000-0000-0000-000000000000"},{"child":"leo","original":"NOUVEAU","subject":null}]');
 perform pg_temp.exige(jsonb_array_length(r)=2 and r->0->>'original'='PRIVE-1' and r->0->>'kid_expect' is null and r->0->>'goal'='but' and (r->1->>'shared')='false' and (r->1->>'goal_active')='true' and r->1->>'id' is not null,'écriture : '||r::text);
 perform retours_effacer(k,(r->1->>'id')::uuid); perform pg_temp.exige(jsonb_array_length(parents_lire(k)->'retours')=2,'effacement');
 perform pg_temp.refuse(format('select retours_ecrire(%L,''[{"id":"bbbbbbbb-0000-0000-0000-000000000001","child":"zoe"}]'')',k),'');   -- un retour d'une autre famille
 -- 4. Changer le code ferme les autres appareils ; l'ancien ne marche plus ; format vérifié
 perform pg_temp.refuse(format('select code_changer(%L,''12'')',k),'4 à 8 chiffres'); perform pg_temp.refuse(format('select code_changer(%L,''12ab'')',k),'4 à 8 chiffres');
 k2 := code_ouvrir('4821')->>'cle'; k := code_changer(k,'907300',true);
 perform pg_temp.exige((parents_lire(k)->>'ouvert')='true' and (parents_lire(k2)->>'ouvert')='false' and (code_ouvrir('4821')->>'ok')='false','changement de code');
 -- 5. Verrouiller rend la clé inutile
 k2 := code_ouvrir('907300')->>'cle'; perform code_fermer(k2); perform pg_temp.exige((parents_lire(k2)->>'ouvert')='false' and (parents_lire(k)->>'ouvert')='true','verrouiller cet appareil seulement');
 -- 6. Essais ratés : attente, même avec le bon code
 for i in 1..4 loop perform pg_temp.exige((code_ouvrir('0000')->>'attendre')='0','essai '||i); end loop;
 r := code_ouvrir('0000'); perform pg_temp.exige((r->>'attendre')::int between 29 and 30,'5e essai : '||r::text);
 r := code_ouvrir('907300'); perform pg_temp.exige(not (r->>'ok')::boolean and (r->>'attendre')::int>0 and r->>'cle' is null,'bon code pendant l''attente : '||r::text);
 perform pg_temp.exige((parents_lire(k)->>'ouvert')='true','un appareil déjà ouvert n''est pas gêné');
end $$;
reset role;
do $$ begin perform pg_temp.exige((select essais from parent_codes)=5,'compteur'); update parent_codes set attendre=now()-interval '1 second',essais=9; end $$;
set local role authenticated; set local request.jwt.claims='{"sub":"11111111-1111-1111-1111-111111111111","role":"authenticated"}';
do $$ begin perform pg_temp.exige((code_ouvrir('1')->>'attendre')::int between 290 and 300,'10e essai : 5 minutes'); end $$;
reset role; update parent_codes set attendre=null,essais=19;
set local role authenticated;
do $$ begin perform pg_temp.exige((code_ouvrir(null)->>'attendre')::int between 3500 and 3600,'20e essai : une heure'); end $$;
-- 7. La famille 2, sans code : comme avant, tout est ouvert chez elle et seulement chez elle ; une clé de l'une ne vaut rien chez l'autre
set local request.jwt.claims='{"sub":"22222222-2222-2222-2222-222222222222","role":"authenticated"}';
do $$ declare r jsonb := parents_lire(); k text; begin
 perform pg_temp.exige(not (r->>'code')::boolean and (r->>'ouvert')::boolean and r::text ~ 'PRIVE-3' and r::text !~ 'PRIVE-1','famille sans code : '||r::text);
 perform pg_temp.exige((code_ouvrir('1234')->>'code')='false','ouvrir sans code'); k := code_changer(null,'1234'); perform set_config('t.k2',k,false);
 perform pg_temp.exige(parents_lire()::text !~ 'PRIVE-3' and parents_lire(k)::text ~ 'PRIVE-3','premier code créé');
end $$;
set local request.jwt.claims='{"sub":"11111111-1111-1111-1111-111111111111","role":"authenticated"}';
do $$ begin perform pg_temp.exige((parents_lire(current_setting('t.k2'))->>'ouvert')='false','clé de la famille 2 chez la 1'); end $$;
-- 8. Personne de connecté, connexion anonyme : rien. Clé périmée : fermé
set local role anon; set local request.jwt.claims='{"role":"anon"}';
do $$ begin perform pg_temp.refuse('select parents_lire()','permission denied'); perform pg_temp.refuse('select code_ouvrir(''1'')','permission denied'); end $$;
reset role; update parent_cles set expire=now()-interval '1 second';
set local role authenticated; set local request.jwt.claims='{"sub":"22222222-2222-2222-2222-222222222222","role":"authenticated"}';
do $$ begin perform pg_temp.exige((parents_lire(current_setting('t.k2'))->>'ouvert')='false','clé périmée'); end $$;
-- 9. Code oublié : retiré par la personne qui gère l'Académie, pour cette famille seulement
reset role;
do $$ begin perform code_oublie('famille 1'); perform pg_temp.exige((select count(*) from parent_codes)=1 and not exists(select 1 from settings where key='parent_lock'),'code oublié'); end $$;
-- 10. La synchro lit et écrit toujours
set local role service_role; insert into teacher_notes(family_id,child) values(current_setting('t.f1')::uuid,'leo');
rollback;
\echo CODE PARENT OK
