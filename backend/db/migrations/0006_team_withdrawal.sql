SET ROLE bicycle_owner;
SET search_path = bicycle, pg_catalog, pg_temp;

CREATE FUNCTION save_entry(p_actor uuid,p_edition uuid,p_team uuid,p_entry uuid,p_riders uuid[],p_reentry boolean)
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
    ELSIF x.status<>(CASE WHEN p_reentry THEN 'withdraw' ELSE 'participating' END) THEN
        RAISE EXCEPTION 'Entry is inactive' USING ERRCODE='P0001';
    END IF;
    IF (p_entry IS NULL OR p_reentry) AND
        (SELECT count(*) FROM entries WHERE edition_identifier=p_edition AND status='participating')
            >= (e.setup->>'max_teams')::int THEN
        RAISE EXCEPTION 'Edition capacity reached' USING ERRCODE='P0001';
    END IF;
    IF p_riders IS NULL OR cardinality(p_riders) NOT BETWEEN (e.setup->>'min_riders_per_team')::int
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
        IF p_reentry THEN
            UPDATE entries SET status='participating', team_name=team.name
            WHERE identifier=p_entry RETURNING * INTO x;
        END IF;
        DELETE FROM entry_riders WHERE entry_identifier=p_entry;
    END IF;
    INSERT INTO entry_riders SELECT x.identifier,identifier,name FROM profiles WHERE identifier=ANY(p_riders);
    RETURN entry_summary(x);
END $$;

CREATE OR REPLACE FUNCTION save_entry(p_actor uuid,p_edition uuid,p_team uuid,p_entry uuid,p_riders uuid[])
RETURNS jsonb LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
    SELECT save_entry(p_actor,p_edition,p_team,p_entry,p_riders,false)
$$;

CREATE FUNCTION patch_entry(p_actor uuid,p_entry uuid,p_status text,p_riders uuid[])
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE x entries; e editions; now_at timestamptz;
BEGIN
    PERFORM profile_role(p_actor,'teams');
    PERFORM pg_advisory_xact_lock(195730);
    IF p_status='participating' THEN
        RETURN save_entry(p_actor,NULL,NULL,p_entry,p_riders,true);
    END IF;
    IF p_status IS DISTINCT FROM 'withdraw' OR p_riders IS NOT NULL THEN
        RAISE EXCEPTION 'Invalid entry transition request' USING ERRCODE='22023';
    END IF;
    SELECT * INTO x FROM entries WHERE identifier=p_entry;
    IF NOT FOUND THEN RAISE EXCEPTION 'Entry not found' USING ERRCODE='P0002'; END IF;
    IF x.representative_user_identifier<>p_actor THEN
        RAISE EXCEPTION 'Forbidden' USING ERRCODE='42501';
    END IF;
    SELECT * INTO e FROM editions WHERE identifier=x.edition_identifier;
    now_at := decision_clock();
    IF x.status<>'participating' OR e.final_state IS NOT NULL OR now_at>=e.scheduled_start THEN
        RAISE EXCEPTION 'Withdrawal unavailable' USING ERRCODE='P0001';
    END IF;
    UPDATE entries SET status=CASE WHEN now_at<=edition_deadline(e) THEN 'withdraw' ELSE 'disqualified' END
    WHERE identifier=p_entry RETURNING * INTO x;
    RETURN entry_summary(x);
END $$;

CREATE OR REPLACE FUNCTION read_entry(p_actor uuid,p_entry uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE x entries;
BEGIN
    SELECT * INTO x FROM entries WHERE identifier=p_entry;
    IF NOT FOUND THEN RAISE EXCEPTION 'Entry not found' USING ERRCODE='P0002'; END IF;
    IF x.representative_user_identifier<>p_actor AND NOT EXISTS (
        SELECT 1 FROM editions WHERE identifier=x.edition_identifier AND owner_identifier=p_actor) THEN
        RAISE EXCEPTION 'Forbidden' USING ERRCODE='42501';
    END IF;
    RETURN entry_summary(x);
END $$;

CREATE OR REPLACE FUNCTION update_entry_names() RETURNS trigger
LANGUAGE plpgsql SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE now_at timestamptz := decision_clock();
BEGIN
    UPDATE entries x SET team_name=NEW.name FROM editions e
        WHERE x.team_identifier=NEW.identifier AND e.identifier=x.edition_identifier
        AND e.final_state IS NULL AND now_at<edition_deadline(e);
    UPDATE entry_riders r SET rider_name=NEW.name FROM entries x JOIN editions e ON e.identifier=x.edition_identifier
        WHERE r.rider_identifier=NEW.identifier AND r.entry_identifier=x.identifier
        AND e.final_state IS NULL AND now_at<edition_deadline(e);
    RETURN NEW;
END $$;

REVOKE ALL ON FUNCTION save_entry(uuid,uuid,uuid,uuid,uuid[],boolean),
    patch_entry(uuid,uuid,text,uuid[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION patch_entry(uuid,uuid,text,uuid[]) TO bicycle_runtime;
RESET ROLE;
