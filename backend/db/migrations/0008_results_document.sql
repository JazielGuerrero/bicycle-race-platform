SET ROLE bicycle_owner;
SET search_path = bicycle, pg_catalog, pg_temp;

ALTER TABLE races ADD COLUMN results_document_identifier uuid UNIQUE REFERENCES attachments(identifier);

CREATE FUNCTION results_document_summary(a attachments, p_race uuid) RETURNS jsonb
LANGUAGE sql STABLE SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT jsonb_build_object('identifier',a.identifier,'filename',a.filename,'size_bytes',a.size_bytes,
    'media_type','application/pdf','href','/api/v1/races/' || p_race || '/results-document')
$$;

CREATE FUNCTION replace_results_document(p_actor uuid,p_race uuid,p_document uuid,p_filename text,p_size integer)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE e editions; a attachments; previous uuid;
BEGIN
    PERFORM profile_role(p_actor,'organisers');
    PERFORM pg_advisory_xact_lock(195730);
    SELECT editions.* INTO e FROM editions JOIN races r ON r.edition_identifier=editions.identifier
        WHERE r.identifier=p_race FOR UPDATE OF editions;
    IF NOT FOUND THEN RAISE EXCEPTION 'Race not found' USING ERRCODE='P0002'; END IF;
    IF e.owner_identifier<>p_actor THEN RAISE EXCEPTION 'Forbidden' USING ERRCODE='42501'; END IF;
    IF e.published_at IS NULL OR e.final_state IS NOT NULL OR decision_clock()<=e.scheduled_start THEN
        RAISE EXCEPTION 'Results document preparation unavailable' USING ERRCODE='P0001';
    END IF;
    SELECT results_document_identifier INTO previous FROM races WHERE identifier=p_race;
    INSERT INTO attachments VALUES(p_document,p_actor,p_filename,p_size) RETURNING * INTO a;
    UPDATE races SET results_document_identifier=a.identifier WHERE identifier=p_race;
    DELETE FROM attachments WHERE identifier=previous;
    RETURN jsonb_build_object('created',previous IS NULL,'item',results_document_summary(a,p_race));
END $$;

CREATE FUNCTION read_results_document(p_actor uuid,p_race uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT results_document_summary(a,r.identifier)
FROM races r JOIN editions e ON e.identifier=r.edition_identifier
JOIN attachments a ON a.identifier=r.results_document_identifier
WHERE r.identifier=p_race AND (e.owner_identifier=p_actor OR e.final_state='completed')
$$;

CREATE OR REPLACE FUNCTION read_results(p_actor uuid,p_race uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE collection jsonb; now_at timestamptz := decision_clock();
BEGIN
    SELECT jsonb_build_object(
        'race_identifier',r.identifier,'published',false,
        'items',coalesce(results.items,'[]'::jsonb),
        'completion_requirements',jsonb_build_object(
            'start_has_passed',coalesce(now_at>e.scheduled_start,false),
            'missing_result_entry_identifiers',coalesce(results.missing,'[]'::jsonb),
            'results_document_present',a.identifier IS NOT NULL,
            'can_complete',e.published_at IS NOT NULL AND e.final_state IS NULL
                AND now_at>e.scheduled_start AND results.missing IS NULL
                AND a.identifier IS NOT NULL))
        || CASE WHEN a.identifier IS NOT NULL THEN
            jsonb_build_object('results_document',results_document_summary(a,r.identifier))
            ELSE '{}'::jsonb END
        INTO collection
        FROM races r JOIN editions e ON e.identifier=r.edition_identifier
        LEFT JOIN attachments a ON a.identifier=r.results_document_identifier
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

REVOKE ALL ON FUNCTION results_document_summary(attachments,uuid),
    replace_results_document(uuid,uuid,uuid,text,integer),read_results_document(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION replace_results_document(uuid,uuid,uuid,text,integer),
    read_results_document(uuid,uuid) TO bicycle_runtime;

RESET ROLE;
