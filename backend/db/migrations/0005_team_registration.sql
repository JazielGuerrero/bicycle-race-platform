SET ROLE bicycle_owner;
SET search_path = bicycle, pg_catalog, pg_temp;

CREATE TABLE entries (
    identifier uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    edition_identifier uuid NOT NULL REFERENCES editions(identifier),
    team_identifier uuid NOT NULL REFERENCES profiles(identifier),
    representative_user_identifier uuid NOT NULL REFERENCES users(identifier),
    status text NOT NULL DEFAULT 'participating' CHECK (status IN ('participating','withdraw','disqualified')),
    team_name text NOT NULL,
    UNIQUE (edition_identifier, team_identifier)
);

CREATE TABLE entry_riders (
    entry_identifier uuid NOT NULL REFERENCES entries(identifier),
    rider_identifier uuid NOT NULL REFERENCES profiles(identifier),
    rider_name text NOT NULL,
    PRIMARY KEY (entry_identifier, rider_identifier)
);

CREATE INDEX entry_riders_rider ON entry_riders(rider_identifier);

CREATE FUNCTION entry_conflicts(e editions, p_entry uuid, p_riders uuid[])
RETURNS TABLE(rider_name text, edition_name text)
LANGUAGE sql STABLE SET search_path = bicycle, pg_catalog, pg_temp AS $$
    SELECT coalesce(own.rider_name,p.name), other.name
    FROM entry_riders r JOIN entries x ON x.identifier=r.entry_identifier
    JOIN editions other ON other.identifier=x.edition_identifier
    JOIN profiles p ON p.identifier=r.rider_identifier
    LEFT JOIN entry_riders own ON own.entry_identifier=p_entry AND own.rider_identifier=r.rider_identifier
    WHERE r.rider_identifier=ANY(p_riders)
        AND x.identifier IS DISTINCT FROM p_entry AND x.status='participating'
        AND other.final_state IS DISTINCT FROM 'cancelled'
        AND (other.identifier=e.identifier OR
            (other.scheduled_start<=e.scheduled_end AND other.scheduled_end>=e.scheduled_start))
$$;

CREATE FUNCTION entry_summary(x entries) RETURNS jsonb
LANGUAGE sql STABLE SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT jsonb_build_object(
    'identifier',x.identifier,'edition_identifier',x.edition_identifier,
    'team_identifier',x.team_identifier,'representative_user_identifier',x.representative_user_identifier,
    'status',x.status,'team',jsonb_build_object('identifier',x.team_identifier,'name',x.team_name),
    'selected_riders',coalesce((SELECT jsonb_agg(jsonb_build_object('identifier',rider_identifier,
        'name',rider_name) ORDER BY lower(rider_name),rider_identifier)
        FROM entry_riders WHERE entry_identifier=x.identifier),'[]'),
    'details_frozen',e.final_state IS NOT NULL OR decision_clock()>=edition_deadline(e),
    'scheduling_conflicts',CASE WHEN x.status='participating' AND e.final_state IS DISTINCT FROM 'cancelled'
        THEN coalesce((SELECT jsonb_agg(message ORDER BY message) FROM (
            SELECT format('%s has a scheduling conflict with %s',rider_name,edition_name) AS message
            FROM entry_conflicts(e,x.identifier,ARRAY(SELECT rider_identifier FROM entry_riders
                WHERE entry_identifier=x.identifier))) conflicts),'[]')
        ELSE '[]'::jsonb END)
FROM editions e WHERE e.identifier=x.edition_identifier
$$;

CREATE FUNCTION save_entry(p_actor uuid,p_edition uuid,p_team uuid,p_entry uuid,p_riders uuid[])
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE e editions; x entries; team profiles; conflict record;
BEGIN
    PERFORM profile_role(p_actor,'teams');
    PERFORM pg_advisory_xact_lock(195730);
    IF p_entry IS NOT NULL THEN
        SELECT * INTO x FROM entries WHERE identifier=p_entry;
        IF NOT FOUND THEN RAISE EXCEPTION 'Entry not found' USING ERRCODE='P0002'; END IF;
        IF x.representative_user_identifier<>p_actor THEN
            RAISE EXCEPTION 'Forbidden' USING ERRCODE='42501';
        END IF;
        p_edition := x.edition_identifier;
        p_team := x.team_identifier;
    END IF;
    SELECT * INTO e FROM editions WHERE identifier=p_edition AND published_at IS NOT NULL;
    IF NOT FOUND THEN RAISE EXCEPTION 'Edition not found' USING ERRCODE='P0002'; END IF;
    team := owned_profile(p_actor,'teams',p_team);
    IF e.final_state IS NOT NULL OR decision_clock()>=edition_deadline(e) THEN
        RAISE EXCEPTION 'Edition not open for registration' USING ERRCODE='P0001';
    END IF;
    IF p_entry IS NULL THEN
        IF EXISTS (SELECT 1 FROM entries WHERE edition_identifier=p_edition AND team_identifier=p_team) THEN
            RAISE EXCEPTION 'Team already has an entry' USING ERRCODE='P0001';
        END IF;
        IF (SELECT count(*) FROM entries WHERE edition_identifier=p_edition AND status='participating')
            >= (e.setup->>'max_teams')::int THEN
            RAISE EXCEPTION 'Edition capacity reached' USING ERRCODE='P0001';
        END IF;
    ELSIF x.status<>'participating' THEN
        RAISE EXCEPTION 'Entry is inactive' USING ERRCODE='P0001';
    END IF;
    IF cardinality(p_riders) NOT BETWEEN (e.setup->>'min_riders_per_team')::int
        AND (e.setup->>'max_riders_per_team')::int
        OR cardinality(p_riders)<>(SELECT count(DISTINCT rider) FROM unnest(p_riders) rider)
        OR EXISTS (SELECT 1 FROM unnest(p_riders) rider WHERE NOT EXISTS (
            SELECT 1 FROM roster_memberships m JOIN profiles p ON p.identifier=m.rider_identifier
            WHERE m.team_identifier=p_team AND p.identifier=rider AND p.owner_identifier=p_actor)) THEN
        RAISE EXCEPTION 'Invalid Rider selection' USING ERRCODE='22023';
    END IF;
    SELECT * INTO conflict FROM entry_conflicts(e,p_entry,p_riders) LIMIT 1;
    IF FOUND THEN
        RAISE EXCEPTION '% has a scheduling conflict with %',conflict.rider_name,conflict.edition_name
            USING ERRCODE='P0001';
    END IF;
    IF p_entry IS NULL THEN
        INSERT INTO entries(edition_identifier,team_identifier,representative_user_identifier,team_name)
            VALUES(p_edition,p_team,p_actor,team.name) RETURNING * INTO x;
    ELSE
        DELETE FROM entry_riders WHERE entry_identifier=p_entry;
    END IF;
    INSERT INTO entry_riders SELECT x.identifier,identifier,name FROM profiles WHERE identifier=ANY(p_riders);
    RETURN entry_summary(x);
END $$;

CREATE FUNCTION read_entry(p_actor uuid,p_entry uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE x entries;
BEGIN
    SELECT * INTO x FROM entries WHERE identifier=p_entry;
    IF NOT FOUND THEN RAISE EXCEPTION 'Entry not found' USING ERRCODE='P0002'; END IF;
    IF x.representative_user_identifier<>p_actor AND NOT EXISTS (
        SELECT 1 FROM editions WHERE identifier=x.edition_identifier AND owner_identifier=p_actor) THEN
        RAISE EXCEPTION 'Entry not found' USING ERRCODE='P0002';
    END IF;
    RETURN entry_summary(x);
END $$;

CREATE OR REPLACE FUNCTION list_owned_entries(p_actor uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
BEGIN
    PERFORM profile_role(p_actor,'teams');
    RETURN (SELECT coalesce(jsonb_agg(entry_summary(x) ORDER BY lower(team_name),identifier),'[]')
        FROM entries x WHERE representative_user_identifier=p_actor);
END $$;

CREATE OR REPLACE FUNCTION read_draft_entries(p_actor uuid,p_edition uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE e editions;
BEGIN
    PERFORM profile_role(p_actor,'organisers');
    SELECT * INTO e FROM editions WHERE identifier=p_edition;
    IF NOT FOUND OR (e.published_at IS NULL AND e.owner_identifier<>p_actor) THEN
        RAISE EXCEPTION 'Edition not found' USING ERRCODE='P0002';
    END IF;
    IF e.owner_identifier<>p_actor THEN RAISE EXCEPTION 'Forbidden' USING ERRCODE='42501'; END IF;
    RETURN (SELECT coalesce(jsonb_agg(entry_summary(x) ORDER BY lower(team_name),identifier),'[]')
        FROM entries x WHERE edition_identifier=p_edition);
END $$;

CREATE FUNCTION update_entry_names() RETURNS trigger
LANGUAGE plpgsql SET search_path = bicycle, pg_catalog, pg_temp AS $$
BEGIN
    UPDATE entries x SET team_name=NEW.name FROM editions e
        WHERE x.team_identifier=NEW.identifier AND e.identifier=x.edition_identifier
        AND e.final_state IS NULL AND decision_clock()<edition_deadline(e);
    UPDATE entry_riders r SET rider_name=NEW.name FROM entries x JOIN editions e ON e.identifier=x.edition_identifier
        WHERE r.rider_identifier=NEW.identifier AND r.entry_identifier=x.identifier
        AND e.final_state IS NULL AND decision_clock()<edition_deadline(e);
    RETURN NEW;
END $$;

CREATE TRIGGER refresh_entry_names AFTER UPDATE OF name ON profiles
FOR EACH ROW EXECUTE FUNCTION update_entry_names();

REVOKE ALL ON FUNCTION entry_conflicts(editions,uuid,uuid[]), entry_summary(entries),
    save_entry(uuid,uuid,uuid,uuid,uuid[]), read_entry(uuid,uuid), update_entry_names() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION save_entry(uuid,uuid,uuid,uuid,uuid[]), read_entry(uuid,uuid) TO bicycle_runtime;
RESET ROLE;
