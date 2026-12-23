SET ROLE bicycle_owner;

SET search_path = bicycle, pg_catalog, pg_temp;

DROP TRIGGER refresh_entry_names ON profiles;

DROP FUNCTION
    bicycle.associate_roster_member(uuid,uuid,uuid),
    bicycle.begin_sign_in(text,text),
    bicycle.completion_document_identifier(uuid,uuid),
    bicycle.completion_requirements(bicycle.editions,timestamp with time zone),
    bicycle.create_edition(uuid,text,uuid,text,integer),
    bicycle.create_profile(uuid,text,text),
    bicycle.demo_seed_needed(),
    bicycle.document_summary(bicycle.attachments,uuid),
    bicycle.edition_deadline(bicycle.editions),
    bicycle.edition_summary(bicycle.editions,uuid),
    bicycle.entry_conflicts(bicycle.editions,uuid,uuid[]),
    bicycle.entry_summary(bicycle.entries),
    bicycle.fail_sign_in(text,text),
    bicycle.initialize_demo(text,jsonb),
    bicycle.list_editions(uuid,boolean),
    bicycle.list_owned_entries(uuid),
    bicycle.list_profiles(uuid,text),
    bicycle.list_roster_members(uuid,uuid),
    bicycle.lock_owned_draft(uuid,uuid),
    bicycle.owned_profile(uuid,text,uuid),
    bicycle.patch_edition(uuid,uuid,jsonb),
    bicycle.patch_entry(uuid,uuid,text,uuid[]),
    bicycle.profile_role(uuid,text),
    bicycle.read_draft_entries(uuid,uuid),
    bicycle.read_edition(uuid,uuid),
    bicycle.read_entry(uuid,uuid),
    bicycle.read_profile(uuid,text,uuid),
    bicycle.read_result(uuid,uuid,uuid),
    bicycle.read_results(uuid,uuid),
    bicycle.read_results_document(uuid,uuid),
    bicycle.read_setup_document(uuid,uuid),
    bicycle.register_user(text,text,text,text),
    bicycle.reject_draft_registration(uuid,uuid),
    bicycle.rename_profile(uuid,text,uuid,text),
    bicycle.replace_results_document(uuid,uuid,uuid,text,integer),
    bicycle.replace_setup_document(uuid,uuid,uuid,text,integer),
    bicycle.resolve_user(uuid),
    bicycle.result_summary(bicycle.entries,bicycle.team_results),
    bicycle.results_document_summary(bicycle.attachments,uuid),
    bicycle.save_entry(uuid,uuid,uuid,uuid,uuid[]),
    bicycle.save_entry(uuid,uuid,uuid,uuid,uuid[],boolean),
    bicycle.save_result(uuid,uuid,uuid,jsonb),
    bicycle.update_entry_names(),
    bicycle.user_summary(bicycle.users),
    bicycle.valid_result(jsonb);
ALTER TABLE users DROP CONSTRAINT users_name_check;

ALTER TABLE users DROP CONSTRAINT users_email_check;

ALTER TABLE users DROP CONSTRAINT users_role_check;

ALTER TABLE profiles DROP CONSTRAINT profiles_kind_check;

ALTER TABLE profiles DROP CONSTRAINT profiles_name_check;

ALTER TABLE attachments DROP CONSTRAINT attachments_size_bytes_check;

ALTER TABLE editions DROP CONSTRAINT editions_name_check;

ALTER TABLE editions DROP CONSTRAINT editions_final_state_check;

ALTER TABLE entries DROP CONSTRAINT entries_status_check;
ALTER TABLE entries ALTER COLUMN status DROP DEFAULT;

ALTER TABLE team_results DROP CONSTRAINT team_results_outcome_check;

ALTER TABLE team_results DROP CONSTRAINT team_results_check;

CREATE FUNCTION acquire_lock(p_key bigint) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT pg_advisory_xact_lock(p_key)
$$;

CREATE FUNCTION acquire_text_lock(p_key text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT pg_advisory_xact_lock(hashtextextended(p_key,0))
$$;

CREATE FUNCTION acquire_shared_lock(p_key bigint) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT pg_advisory_xact_lock_shared(p_key)
$$;

CREATE FUNCTION seed_marker() RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT EXISTS (SELECT 1 FROM demo_seed_marker)
$$;

CREATE FUNCTION insert_seed_marker() RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
INSERT INTO demo_seed_marker VALUES(true)
$$;

CREATE FUNCTION insert_user(p_name text, p_email text, p_password_hash text, p_role text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
INSERT INTO users (name,email,password_hash,role) VALUES (p_name,p_email,p_password_hash,p_role) RETURNING to_jsonb(users)
$$;

CREATE FUNCTION resolve_user(p_id uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT jsonb_build_object('identifier',identifier,'name',name,'role',role) FROM users WHERE identifier=p_id
$$;

CREATE FUNCTION user_by_email(p_key text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT to_jsonb(t) FROM users t WHERE email=p_key
$$;

CREATE FUNCTION delete_failures(p_email text, p_address text, p_before timestamptz) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
DELETE FROM sign_in_failures WHERE email=p_email AND address=p_address AND failed_at<=p_before
$$;

CREATE FUNCTION count_failures(p_email text, p_address text) RETURNS bigint
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT count(*) FROM sign_in_failures WHERE email=p_email AND address=p_address
$$;

CREATE FUNCTION insert_failure(p_email text, p_address text, p_failed_at timestamptz) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
INSERT INTO sign_in_failures (email,address,failed_at) VALUES (p_email,p_address,p_failed_at) RETURNING to_jsonb(sign_in_failures)
$$;

CREATE FUNCTION insert_profile(p_owner_identifier uuid, p_kind text, p_name text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
INSERT INTO profiles (owner_identifier,kind,name) VALUES (p_owner_identifier,p_kind,p_name) RETURNING to_jsonb(profiles)
$$;

CREATE FUNCTION profile_by_id(p_key uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT to_jsonb(t) FROM profiles t WHERE identifier=p_key
$$;

CREATE FUNCTION profiles_by_owner(p_owner uuid, p_kind text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT coalesce(jsonb_agg(to_jsonb(t)), '[]') FROM profiles t WHERE owner_identifier=p_owner AND kind=p_kind
$$;

CREATE FUNCTION update_profile(p_id uuid, p_name text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
UPDATE profiles SET name=p_name WHERE identifier=p_id RETURNING to_jsonb(profiles)
$$;

CREATE FUNCTION insert_membership(p_team uuid, p_rider uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
INSERT INTO roster_memberships(team_identifier,rider_identifier) VALUES(p_team,p_rider) ON CONFLICT DO NOTHING RETURNING to_jsonb(roster_memberships)
$$;

CREATE FUNCTION memberships_by_team(p_team uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT coalesce(jsonb_agg(to_jsonb(t)), '[]') FROM roster_memberships t WHERE team_identifier=p_team
$$;

CREATE FUNCTION insert_attachment(p_identifier uuid, p_owner_identifier uuid, p_filename text, p_size_bytes integer) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
INSERT INTO attachments (identifier,owner_identifier,filename,size_bytes) VALUES (p_identifier,p_owner_identifier,p_filename,p_size_bytes) RETURNING to_jsonb(attachments)
$$;

CREATE FUNCTION attachment_by_id(p_key uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT to_jsonb(t) FROM attachments t WHERE identifier=p_key
$$;

CREATE FUNCTION delete_attachment(p_id uuid) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
DELETE FROM attachments WHERE identifier=p_id
$$;

CREATE FUNCTION insert_edition(p_owner_identifier uuid, p_name text, p_setup_document_identifier uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
INSERT INTO editions (owner_identifier,name,setup_document_identifier) VALUES (p_owner_identifier,p_name,p_setup_document_identifier) RETURNING to_jsonb(editions)
$$;

CREATE FUNCTION edition_by_id(p_key uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT to_jsonb(t) FROM editions t WHERE identifier=p_key
$$;

CREATE FUNCTION all_editions() RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT coalesce(jsonb_agg(to_jsonb(t)), '[]') FROM editions t WHERE true
$$;

CREATE FUNCTION update_edition(p_id uuid, p_name text, p_setup jsonb, p_scheduled_start timestamptz, p_scheduled_end timestamptz, p_published_at timestamptz, p_final_state text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
UPDATE editions SET name=p_name,setup=p_setup,scheduled_start=p_scheduled_start,scheduled_end=p_scheduled_end,published_at=p_published_at,final_state=p_final_state WHERE identifier=p_id RETURNING to_jsonb(editions)
$$;

CREATE FUNCTION update_setup_document(p_id uuid, p_setup_document_identifier uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
UPDATE editions SET setup_document_identifier=p_setup_document_identifier WHERE identifier=p_id RETURNING to_jsonb(editions)
$$;

CREATE FUNCTION insert_race(p_edition_identifier uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
INSERT INTO races (edition_identifier) VALUES (p_edition_identifier) RETURNING to_jsonb(races)
$$;

CREATE FUNCTION race_by_id(p_key uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT to_jsonb(t) FROM races t WHERE identifier=p_key
$$;

CREATE FUNCTION race_by_edition(p_key uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT to_jsonb(t) FROM races t WHERE edition_identifier=p_key
$$;

CREATE FUNCTION update_route(p_id uuid, p_route_text text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
UPDATE races SET route_text=p_route_text WHERE identifier=p_id RETURNING to_jsonb(races)
$$;

CREATE FUNCTION update_results_document(p_id uuid, p_results_document_identifier uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
UPDATE races SET results_document_identifier=p_results_document_identifier WHERE identifier=p_id RETURNING to_jsonb(races)
$$;

CREATE FUNCTION insert_entry(p_edition_identifier uuid, p_team_identifier uuid, p_representative_user_identifier uuid, p_team_name text, p_status text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
INSERT INTO entries (edition_identifier,team_identifier,representative_user_identifier,team_name,status) VALUES (p_edition_identifier,p_team_identifier,p_representative_user_identifier,p_team_name,p_status) RETURNING to_jsonb(entries)
$$;

CREATE FUNCTION entry_by_id(p_key uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT to_jsonb(t) FROM entries t WHERE identifier=p_key
$$;

CREATE FUNCTION entries_by_edition(p_edition uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT coalesce(jsonb_agg(to_jsonb(t)), '[]') FROM entries t WHERE edition_identifier=p_edition
$$;

CREATE FUNCTION entries_by_owner(p_owner uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT coalesce(jsonb_agg(to_jsonb(t)), '[]') FROM entries t WHERE representative_user_identifier=p_owner
$$;

CREATE FUNCTION entries_by_team(p_team uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT coalesce(jsonb_agg(to_jsonb(t)), '[]') FROM entries t WHERE team_identifier=p_team
$$;

CREATE FUNCTION entry_riders_by_rider(p_rider uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT coalesce(jsonb_agg(to_jsonb(t)), '[]') FROM entry_riders t WHERE rider_identifier=p_rider
$$;

CREATE FUNCTION entry_riders_by_entry(p_entry uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT coalesce(jsonb_agg(to_jsonb(t)), '[]') FROM entry_riders t WHERE entry_identifier=p_entry
$$;

CREATE FUNCTION update_entry(p_id uuid, p_status text, p_team_name text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
UPDATE entries SET status=p_status,team_name=p_team_name WHERE identifier=p_id RETURNING to_jsonb(entries)
$$;

CREATE FUNCTION update_rider_name(p_entry uuid, p_rider uuid, p_name text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
UPDATE entry_riders SET rider_name=p_name WHERE entry_identifier=p_entry AND rider_identifier=p_rider
$$;

CREATE FUNCTION delete_entry_riders(p_id uuid) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
DELETE FROM entry_riders WHERE entry_identifier=p_id
$$;

CREATE FUNCTION insert_entry_rider(p_entry_identifier uuid, p_rider_identifier uuid, p_rider_name text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
INSERT INTO entry_riders (entry_identifier,rider_identifier,rider_name) VALUES (p_entry_identifier,p_rider_identifier,p_rider_name) RETURNING to_jsonb(entry_riders)
$$;

CREATE FUNCTION result_by_entry(p_key uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT to_jsonb(t) || jsonb_build_object('duration_seconds', t.duration_seconds::text)
FROM team_results t WHERE entry_identifier=p_key
$$;

CREATE FUNCTION upsert_result(p_entry uuid, p_outcome text, p_position numeric, p_duration numeric) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
INSERT INTO team_results(entry_identifier,outcome,position,duration_seconds) VALUES(p_entry,p_outcome,p_position,p_duration) ON CONFLICT(entry_identifier) DO UPDATE SET outcome=EXCLUDED.outcome,position=EXCLUDED.position,duration_seconds=EXCLUDED.duration_seconds RETURNING to_jsonb(team_results) ||
    jsonb_build_object('duration_seconds', team_results.duration_seconds::text)
$$;

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA bicycle FROM PUBLIC;

GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA bicycle TO bicycle_runtime;

REVOKE EXECUTE ON FUNCTION seed_marker(), insert_seed_marker() FROM bicycle_runtime;

RESET ROLE;
