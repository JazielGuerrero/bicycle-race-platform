SET ROLE bicycle_owner;
SET search_path = bicycle, pg_catalog, pg_temp;

-- Result rows are valid by table constraint. The document reference is committed
-- only after the PDF has been durably saved.
CREATE FUNCTION completion_requirements(e editions, now_at timestamptz) RETURNS jsonb
LANGUAGE sql STABLE SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT jsonb_build_object(
    'start_has_passed',coalesce(now_at>e.scheduled_start,false),
    'missing_result_entry_identifiers',coalesce(missing.identifiers,'[]'::jsonb),
    'results_document_present',r.results_document_identifier IS NOT NULL,
    'can_complete',coalesce(e.published_at IS NOT NULL AND e.final_state IS NULL
        AND now_at>=edition_deadline(e) AND now_at>e.scheduled_start
        AND missing.identifiers IS NULL AND r.results_document_identifier IS NOT NULL,false))
FROM races r
CROSS JOIN LATERAL (
    SELECT jsonb_agg(x.identifier ORDER BY x.identifier) AS identifiers
    FROM entries x LEFT JOIN team_results t ON t.entry_identifier=x.identifier
    WHERE x.edition_identifier=e.identifier AND x.status='participating'
        AND t.entry_identifier IS NULL
) missing
WHERE r.edition_identifier=e.identifier
$$;

REVOKE ALL ON FUNCTION completion_requirements(editions,timestamptz) FROM PUBLIC;

CREATE OR REPLACE FUNCTION patch_edition(p_actor uuid,p_edition uuid,p_patch jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE e editions; v jsonb; z text; s timestamptz; t timestamptz; k text; now_at timestamptz; organiser jsonb;
BEGIN
    PERFORM profile_role(p_actor,'organisers');
    PERFORM pg_advisory_xact_lock(195730);
    SELECT * INTO e FROM editions WHERE identifier=p_edition FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Edition not found' USING ERRCODE='P0002'; END IF;
    IF e.owner_identifier<>p_actor THEN RAISE EXCEPTION 'Forbidden' USING ERRCODE='42501'; END IF;
    IF p_patch ? 'status' THEN
        IF p_patch <> jsonb_build_object('status',p_patch->'status') THEN
            RAISE EXCEPTION 'Status requires a separate patch' USING ERRCODE='22023';
        END IF;
        IF e.final_state IS NOT NULL THEN
            RAISE EXCEPTION 'Edition is final' USING ERRCODE='P0001';
        END IF;
        IF p_patch->>'status' = 'cancelled' THEN
            UPDATE editions SET final_state='cancelled'
                WHERE identifier=p_edition RETURNING * INTO e;
        ELSIF p_patch->>'status' = 'completed' THEN
            IF NOT (completion_requirements(e, decision_clock())->>'can_complete')::boolean THEN
                RAISE EXCEPTION 'Edition completion requirements unmet' USING ERRCODE='P0001';
            END IF;
            UPDATE editions SET final_state='completed'
                WHERE identifier=p_edition RETURNING * INTO e;
        ELSIF p_patch->>'status' = 'planned' AND e.published_at IS NULL THEN
            IF NOT (e.setup ?& ARRAY['edition_year','responsible_organiser_identifier',
                'scheduled_start','scheduled_end','time_zone','min_teams','max_teams',
                'min_riders_per_team','max_riders_per_team']) OR NOT EXISTS (
                SELECT 1 FROM races WHERE edition_identifier=p_edition AND route_text IS NOT NULL
            ) THEN
                RAISE EXCEPTION 'Incomplete Edition setup' USING ERRCODE='22023';
            END IF;
            SELECT jsonb_build_object('identifier',identifier,'name',name) INTO organiser
                FROM profiles WHERE identifier=(e.setup->>'responsible_organiser_identifier')::uuid
                AND owner_identifier=p_actor AND kind='organisers' FOR SHARE;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'Invalid responsible Organiser' USING ERRCODE='22023';
            END IF;
            now_at := decision_clock();
            IF now_at > edition_deadline(e) - interval '168 hours' THEN
                RAISE EXCEPTION 'Publication cutoff passed' USING ERRCODE='P0001';
            END IF;
            UPDATE editions SET published_at=now_at,
                setup=setup || jsonb_build_object('published_organiser',organiser)
                WHERE identifier=p_edition RETURNING * INTO e;
        ELSE
            RAISE EXCEPTION 'Invalid transition' USING ERRCODE='P0001';
        END IF;
        RETURN edition_summary(e,p_actor);
    END IF;
    IF e.published_at IS NOT NULL OR e.final_state IS NOT NULL THEN
        RAISE EXCEPTION 'Edition setup is locked' USING ERRCODE='P0001';
    END IF;
    v := jsonb_strip_nulls(e.setup || (p_patch - 'name' - 'route_text'));
    IF v ? 'responsible_organiser_identifier' AND NOT EXISTS (
        SELECT 1 FROM profiles WHERE identifier=(v->>'responsible_organiser_identifier')::uuid
        AND owner_identifier=p_actor AND kind='organisers') THEN
        RAISE EXCEPTION 'Invalid responsible Organiser' USING ERRCODE='22023';
    END IF;
    IF (v->>'min_teams')::numeric > (v->>'max_teams')::numeric OR
       (v->>'min_riders_per_team')::numeric > (v->>'max_riders_per_team')::numeric THEN
        RAISE EXCEPTION 'Minimum exceeds maximum' USING ERRCODE='22023';
    END IF;
    z := v->>'time_zone';
    s := (v->>'scheduled_start')::timestamptz;
    t := (v->>'scheduled_end')::timestamptz;
    IF s >= t THEN RAISE EXCEPTION 'Invalid schedule' USING ERRCODE='22023'; END IF;
    IF z IS NOT NULL THEN
        FOREACH k IN ARRAY ARRAY['scheduled_start','scheduled_end'] LOOP
            IF (v->>k)::timestamptz AT TIME ZONE z <> (v->>k)::timestamp THEN
                RAISE EXCEPTION 'Schedule offset disagrees with time zone' USING ERRCODE='22023';
            END IF;
        END LOOP;
        IF (s AT TIME ZONE z)::date <> (t AT TIME ZONE z)::date THEN
            RAISE EXCEPTION 'Schedule must be on one local date' USING ERRCODE='22023';
        END IF;
    END IF;
    UPDATE editions SET setup=v,scheduled_start=s,scheduled_end=t,name=coalesce(p_patch->>'name',name)
        WHERE identifier=p_edition RETURNING * INTO e;
    IF p_patch ? 'route_text' THEN
        UPDATE races SET route_text=p_patch->>'route_text' WHERE edition_identifier=p_edition;
    END IF;
    RETURN edition_summary(e,p_actor);
END $$;

CREATE OR REPLACE FUNCTION read_result(p_actor uuid,p_race uuid,p_entry uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE item jsonb;
BEGIN
    SELECT result_summary(x,t) INTO item
        FROM races r JOIN editions e ON e.identifier=r.edition_identifier
        JOIN entries x ON x.edition_identifier=e.identifier
        JOIN team_results t ON t.entry_identifier=x.identifier
        WHERE r.identifier=p_race AND x.identifier=p_entry AND x.status='participating'
            AND (e.owner_identifier=p_actor OR e.final_state='completed');
    IF NOT FOUND THEN RAISE EXCEPTION 'Result not found' USING ERRCODE='P0002'; END IF;
    RETURN item;
END $$;

CREATE OR REPLACE FUNCTION read_results(p_actor uuid,p_race uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE collection jsonb; now_at timestamptz := decision_clock();
BEGIN
    SELECT jsonb_build_object(
        'race_identifier',r.identifier,'published',coalesce(e.final_state='completed',false),
        'items',coalesce(results.items,'[]'::jsonb))
        || CASE WHEN e.owner_identifier=p_actor THEN
            jsonb_build_object('completion_requirements',completion_requirements(e,now_at))
            ELSE '{}'::jsonb END
        || CASE WHEN a.identifier IS NOT NULL THEN
            jsonb_build_object('results_document',results_document_summary(a,r.identifier))
            ELSE '{}'::jsonb END
        INTO collection
        FROM races r JOIN editions e ON e.identifier=r.edition_identifier
        LEFT JOIN attachments a ON a.identifier=r.results_document_identifier
        CROSS JOIN LATERAL (
            SELECT jsonb_agg(result_summary(x,t)
                ORDER BY t.position NULLS LAST,x.identifier)
                FILTER (WHERE t.entry_identifier IS NOT NULL) AS items
            FROM entries x LEFT JOIN team_results t ON t.entry_identifier=x.identifier
            WHERE x.edition_identifier=e.identifier AND x.status='participating'
        ) results
        WHERE r.identifier=p_race AND (e.owner_identifier=p_actor OR e.final_state='completed');
    IF NOT FOUND THEN RAISE EXCEPTION 'Race not found' USING ERRCODE='P0002'; END IF;
    RETURN collection;
END $$;

-- The Editions adapter checks the ready file before committing completion.
CREATE FUNCTION completion_document_identifier(p_actor uuid,p_edition uuid) RETURNS uuid
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT r.results_document_identifier
FROM races r JOIN editions e ON e.identifier=r.edition_identifier
WHERE e.identifier=p_edition AND e.owner_identifier=p_actor AND e.final_state='completed'
$$;

REVOKE ALL ON FUNCTION completion_document_identifier(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION completion_document_identifier(uuid,uuid) TO bicycle_runtime;

RESET ROLE;
