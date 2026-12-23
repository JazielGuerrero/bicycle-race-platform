SET ROLE bicycle_owner;
SET search_path = bicycle, pg_catalog, pg_temp;
SET TIME ZONE 'UTC';

CREATE TABLE attachments (
    identifier uuid PRIMARY KEY,
    owner_identifier uuid NOT NULL REFERENCES users(identifier),
    filename text NOT NULL,
    size_bytes integer NOT NULL CHECK (size_bytes BETWEEN 1 AND 10485760)
);
CREATE TABLE editions (
    identifier uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_identifier uuid NOT NULL REFERENCES users(identifier),
    name text NOT NULL CHECK (btrim(name) <> ''),
    setup_document_identifier uuid NOT NULL REFERENCES attachments(identifier),
    setup jsonb NOT NULL DEFAULT '{}',
    scheduled_start timestamptz,
    scheduled_end timestamptz,
    published_at timestamptz,
    final_state text CHECK (final_state IN ('cancelled', 'completed'))
);
CREATE TABLE races (
    identifier uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    edition_identifier uuid NOT NULL UNIQUE REFERENCES editions(identifier),
    route_text text
);

CREATE FUNCTION document_summary(a attachments, p_edition uuid) RETURNS jsonb
LANGUAGE sql STABLE SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT jsonb_build_object('identifier',a.identifier,'filename',a.filename,'size_bytes',a.size_bytes,
    'media_type','application/pdf','href','/api/v1/editions/' || p_edition || '/setup-document')
$$;

CREATE FUNCTION edition_summary(e editions, p_actor uuid) RETURNS jsonb
LANGUAGE sql STABLE SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
SELECT jsonb_strip_nulls((e.setup - 'responsible_organiser_identifier' - 'scheduled_start' - 'scheduled_end')
    || jsonb_build_object('identifier',e.identifier,'name',e.name,'type','one_day',
       'status',coalesce(e.final_state,'draft'),
       'owner_user_identifier',CASE WHEN p_actor=e.owner_identifier THEN e.owner_identifier END,
       'race',jsonb_build_object('identifier',r.identifier,'route_text',r.route_text),
       'setup_document',document_summary(a,e.identifier),
       'responsible_organiser',CASE WHEN p.identifier IS NOT NULL THEN
           jsonb_build_object('identifier',p.identifier,'name',p.name) END,
       'scheduled_start',e.scheduled_start,
       'scheduled_end',e.scheduled_end,
       'registration_deadline',CASE WHEN e.setup ? 'time_zone' THEN
          ((e.scheduled_start AT TIME ZONE (e.setup->>'time_zone'))::date - 14)::timestamp AT TIME ZONE 'UTC' END))
FROM races r JOIN attachments a ON a.identifier=e.setup_document_identifier
LEFT JOIN profiles p ON p.identifier=(e.setup->>'responsible_organiser_identifier')::uuid
WHERE r.edition_identifier=e.identifier
$$;

CREATE FUNCTION create_edition(p_actor uuid,p_name text,p_document uuid,p_filename text,p_size integer)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE e editions;
BEGIN
    PERFORM profile_role(p_actor,'organisers');
    INSERT INTO attachments VALUES(p_document,p_actor,p_filename,p_size);
    INSERT INTO editions(owner_identifier,name,setup_document_identifier)
        VALUES(p_actor,p_name,p_document) RETURNING * INTO e;
    INSERT INTO races(edition_identifier) VALUES(e.identifier);
    RETURN edition_summary(e,p_actor);
END $$;

CREATE FUNCTION list_editions(p_actor uuid,p_owned boolean) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
BEGIN
    IF p_owned THEN PERFORM profile_role(p_actor,'organisers'); END IF;
    RETURN (SELECT coalesce(jsonb_agg(edition_summary(e,CASE WHEN p_owned THEN p_actor END)
        ORDER BY e.scheduled_start NULLS LAST,e.identifier),'[]')
        FROM editions e WHERE (p_owned AND owner_identifier=p_actor) OR
        (NOT p_owned AND published_at IS NOT NULL));
END $$;

CREATE FUNCTION read_edition(p_actor uuid,p_edition uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT edition_summary(e,p_actor) FROM editions e WHERE identifier=p_edition
    AND (owner_identifier=p_actor OR published_at IS NOT NULL)
$$;

CREATE FUNCTION lock_owned_draft(p_actor uuid,p_edition uuid) RETURNS editions
LANGUAGE plpgsql SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE e editions;
BEGIN
    PERFORM profile_role(p_actor,'organisers');
    SELECT * INTO e FROM editions WHERE identifier=p_edition FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Edition not found' USING ERRCODE='P0002'; END IF;
    IF e.owner_identifier<>p_actor THEN RAISE EXCEPTION 'Forbidden' USING ERRCODE='42501'; END IF;
    IF e.published_at IS NOT NULL OR e.final_state IS NOT NULL THEN
        RAISE EXCEPTION 'Edition setup is locked' USING ERRCODE='P0001';
    END IF;
    RETURN e;
END $$;

CREATE FUNCTION patch_edition(p_actor uuid,p_edition uuid,p_patch jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE e editions; v jsonb; z text; s timestamptz; t timestamptz; k text;
BEGIN
    e := lock_owned_draft(p_actor,p_edition);
    IF p_patch ? 'status' THEN RAISE EXCEPTION 'Invalid transition' USING ERRCODE='P0001'; END IF;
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

CREATE FUNCTION replace_setup_document(p_actor uuid,p_edition uuid,p_document uuid,p_filename text,p_size integer)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE a attachments; e editions;
BEGIN
    e := lock_owned_draft(p_actor,p_edition);
    INSERT INTO attachments VALUES(p_document,p_actor,p_filename,p_size) RETURNING * INTO a;
    UPDATE editions SET setup_document_identifier=a.identifier WHERE identifier=p_edition;
    DELETE FROM attachments WHERE identifier=e.setup_document_identifier;
    RETURN document_summary(a,p_edition);
END $$;

CREATE FUNCTION active_attachment_identifiers() RETURNS uuid[]
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT coalesce(array_agg(identifier),'{}') FROM attachments
$$;

CREATE FUNCTION read_setup_document(p_actor uuid,p_edition uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
SELECT document_summary(a,e.identifier) FROM editions e JOIN attachments a ON a.identifier=e.setup_document_identifier
WHERE e.identifier=p_edition AND (e.owner_identifier=p_actor OR e.published_at IS NOT NULL)
$$;

CREATE FUNCTION read_draft_entries(p_actor uuid,p_edition uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
BEGIN
    IF read_edition(p_actor,p_edition) IS NULL THEN
        RAISE EXCEPTION 'Edition not found' USING ERRCODE='P0002';
    END IF;
    PERFORM profile_role(p_actor,'organisers');
    RETURN '[]'::jsonb;
END $$;

CREATE FUNCTION reject_draft_registration(p_actor uuid,p_edition uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
BEGIN
    PERFORM profile_role(p_actor,'teams');
    RAISE EXCEPTION 'Edition not open for registration' USING ERRCODE='P0002';
END $$;

CREATE FUNCTION list_owned_entries(p_actor uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
BEGIN
    PERFORM profile_role(p_actor,'teams');
    RETURN '[]'::jsonb;
END $$;

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA bicycle FROM PUBLIC;
GRANT EXECUTE ON FUNCTION create_edition(uuid,text,uuid,text,integer), list_editions(uuid,boolean),
    read_edition(uuid,uuid), patch_edition(uuid,uuid,jsonb), replace_setup_document(uuid,uuid,uuid,text,integer),
    read_setup_document(uuid,uuid), active_attachment_identifiers(), read_draft_entries(uuid,uuid), reject_draft_registration(uuid,uuid),
    list_owned_entries(uuid) TO bicycle_runtime;
RESET ROLE;
