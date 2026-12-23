SET ROLE bicycle_owner;
SET search_path = bicycle, pg_catalog, pg_temp;

CREATE FUNCTION valid_result(p_payload jsonb) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT coalesce(
    p_payload = '{"outcome":"did_not_finish"}'::jsonb OR (
        p_payload->>'outcome' = 'finished'
        AND p_payload - 'outcome' - 'position' - 'duration_seconds' = '{}'::jsonb
        AND jsonb_typeof(p_payload->'position') = 'number'
        AND p_payload->>'position' ~ '^[1-9][0-9]*$'
        AND jsonb_typeof(p_payload->'duration_seconds') = 'string'
        AND p_payload->>'duration_seconds' ~ '^[0-9]*[1-9][0-9]*$'
    ), false)
$$;

CREATE TABLE team_results (
    identifier uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    entry_identifier uuid NOT NULL UNIQUE REFERENCES entries(identifier),
    outcome text NOT NULL CHECK (outcome IN ('finished','did_not_finish')),
    position numeric,
    duration_seconds numeric,
    CHECK (
        (outcome='finished' AND position IS NOT NULL AND duration_seconds IS NOT NULL
            AND position>0 AND position<'Infinity'::numeric AND position=trunc(position)
            AND duration_seconds>0 AND duration_seconds<'Infinity'::numeric
            AND duration_seconds=trunc(duration_seconds))
        OR (outcome='did_not_finish' AND position IS NULL AND duration_seconds IS NULL)
    )
);

CREATE FUNCTION result_summary(x entries, t team_results) RETURNS jsonb
LANGUAGE sql STABLE SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT jsonb_build_object('entry_identifier',x.identifier,
    'team',jsonb_build_object('identifier',x.team_identifier,'name',x.team_name),
    'outcome',t.outcome) || CASE WHEN t.outcome='finished' THEN
        jsonb_build_object('position',t.position,'duration_seconds',t.duration_seconds::text)
        ELSE '{}'::jsonb END
$$;

CREATE FUNCTION save_result(p_actor uuid,p_race uuid,p_entry uuid,p_payload jsonb)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE e editions; x entries; t team_results; created boolean;
BEGIN
    PERFORM profile_role(p_actor,'organisers');
    PERFORM pg_advisory_xact_lock(195730);
    SELECT editions.* INTO e FROM editions JOIN races r ON r.edition_identifier=editions.identifier
        WHERE r.identifier=p_race FOR UPDATE OF editions;
    IF NOT FOUND OR (e.published_at IS NULL AND e.owner_identifier<>p_actor) THEN
        RAISE EXCEPTION 'Race not found' USING ERRCODE='P0002';
    END IF;
    IF e.owner_identifier<>p_actor THEN RAISE EXCEPTION 'Forbidden' USING ERRCODE='42501'; END IF;
    SELECT * INTO x FROM entries WHERE identifier=p_entry AND edition_identifier=e.identifier;
    IF NOT FOUND THEN RAISE EXCEPTION 'Entry not found' USING ERRCODE='P0002'; END IF;
    IF e.published_at IS NULL OR e.final_state IS NOT NULL OR decision_clock()<=e.scheduled_start
        OR x.status<>'participating' THEN
        RAISE EXCEPTION 'Result preparation unavailable' USING ERRCODE='P0001';
    END IF;
    IF NOT valid_result(p_payload) THEN
        RAISE EXCEPTION 'Invalid result' USING ERRCODE='22023';
    END IF;
    created := NOT EXISTS (SELECT 1 FROM team_results WHERE entry_identifier=p_entry);
    INSERT INTO team_results(entry_identifier,outcome,position,duration_seconds)
        VALUES(p_entry,p_payload->>'outcome',(p_payload->>'position')::numeric,
            (p_payload->>'duration_seconds')::numeric)
        ON CONFLICT (entry_identifier) DO UPDATE SET outcome=EXCLUDED.outcome,
            position=EXCLUDED.position,duration_seconds=EXCLUDED.duration_seconds
        RETURNING * INTO t;
    RETURN jsonb_build_object('created',created,'item',result_summary(x,t));
END $$;

CREATE FUNCTION read_result(p_actor uuid,p_race uuid,p_entry uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE item jsonb;
BEGIN
    SELECT result_summary(x,t) INTO item
        FROM races r JOIN editions e ON e.identifier=r.edition_identifier
        JOIN entries x ON x.edition_identifier=e.identifier
        JOIN team_results t ON t.entry_identifier=x.identifier
        WHERE r.identifier=p_race AND x.identifier=p_entry AND x.status='participating'
            AND e.owner_identifier=p_actor;
    IF NOT FOUND THEN RAISE EXCEPTION 'Result not found' USING ERRCODE='P0002'; END IF;
    RETURN item;
END $$;

CREATE FUNCTION read_results(p_actor uuid,p_race uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE collection jsonb;
BEGIN
    SELECT jsonb_build_object(
        'race_identifier',r.identifier,'published',false,
        'items',coalesce(results.items,'[]'::jsonb),
        'completion_requirements',jsonb_build_object(
            'start_has_passed',coalesce(decision_clock()>e.scheduled_start,false),
            'missing_result_entry_identifiers',coalesce(results.missing,'[]'::jsonb),
            'results_document_present',false,'can_complete',false))
        INTO collection
        FROM races r JOIN editions e ON e.identifier=r.edition_identifier
        CROSS JOIN LATERAL (
            SELECT jsonb_agg(result_summary(x,t)
                ORDER BY t.position NULLS LAST,x.identifier)
                FILTER (WHERE t.entry_identifier IS NOT NULL) AS items,
                jsonb_agg(x.identifier ORDER BY x.identifier)
                FILTER (WHERE t.entry_identifier IS NULL) AS missing
            FROM entries x LEFT JOIN team_results t ON t.entry_identifier=x.identifier
            WHERE x.edition_identifier=e.identifier AND x.status='participating'
        ) results
        WHERE r.identifier=p_race AND e.owner_identifier=p_actor;
    IF NOT FOUND THEN RAISE EXCEPTION 'Race not found' USING ERRCODE='P0002'; END IF;
    RETURN collection;
END $$;

REVOKE ALL ON FUNCTION valid_result(jsonb),result_summary(entries,team_results),
    save_result(uuid,uuid,uuid,jsonb),read_result(uuid,uuid,uuid),read_results(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION save_result(uuid,uuid,uuid,jsonb),read_result(uuid,uuid,uuid),
    read_results(uuid,uuid) TO bicycle_runtime;

RESET ROLE;
