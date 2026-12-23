SET ROLE bicycle_owner;
SET search_path = bicycle, pg_catalog, pg_temp;

CREATE FUNCTION edition_deadline(e editions) RETURNS timestamptz
LANGUAGE sql STABLE SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT ((e.scheduled_start AT TIME ZONE (e.setup->>'time_zone'))::date - 14)::timestamp AT TIME ZONE 'UTC'
$$;

REVOKE ALL ON FUNCTION edition_deadline(editions) FROM PUBLIC;

CREATE OR REPLACE FUNCTION edition_summary(e editions, p_actor uuid) RETURNS jsonb
LANGUAGE sql VOLATILE SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT jsonb_strip_nulls((e.setup - 'responsible_organiser_identifier' - 'scheduled_start' - 'scheduled_end' - 'published_organiser')
    || jsonb_build_object('identifier',e.identifier,'name',e.name,'type','one_day',
       'status',coalesce(e.final_state, CASE WHEN e.published_at IS NULL THEN 'draft'
           WHEN decision_clock() >= edition_deadline(e) THEN 'confirmed' ELSE 'planned' END),
       'owner_user_identifier',CASE WHEN p_actor=e.owner_identifier THEN e.owner_identifier END,
       'race',jsonb_build_object('identifier',r.identifier,'route_text',r.route_text),
       'setup_document',document_summary(a,e.identifier),
       'responsible_organiser',CASE WHEN e.published_at IS NOT NULL THEN e.setup->'published_organiser'
           WHEN p.identifier IS NOT NULL THEN jsonb_build_object('identifier',p.identifier,'name',p.name) END,
       'scheduled_start',e.scheduled_start,
       'scheduled_end',e.scheduled_end,
       'registration_deadline',edition_deadline(e)))
FROM races r JOIN attachments a ON a.identifier=e.setup_document_identifier
LEFT JOIN profiles p ON p.identifier=(e.setup->>'responsible_organiser_identifier')::uuid
WHERE r.edition_identifier=e.identifier
$$;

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

CREATE OR REPLACE FUNCTION reject_draft_registration(p_actor uuid,p_edition uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
BEGIN
    PERFORM profile_role(p_actor,'teams');
    IF EXISTS (SELECT 1 FROM editions WHERE identifier=p_edition AND published_at IS NOT NULL) THEN
        RAISE EXCEPTION 'Edition not open for registration' USING ERRCODE='P0001';
    END IF;
    RAISE EXCEPTION 'Edition not open for registration' USING ERRCODE='P0002';
END $$;

RESET ROLE;
