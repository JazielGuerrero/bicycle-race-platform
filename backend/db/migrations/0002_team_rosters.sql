SET ROLE bicycle_owner;
SET search_path = bicycle, pg_catalog, pg_temp;

CREATE TABLE roster_memberships (
    identifier uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    team_identifier uuid NOT NULL REFERENCES profiles(identifier),
    rider_identifier uuid NOT NULL REFERENCES profiles(identifier),
    UNIQUE (team_identifier, rider_identifier)
);

CREATE FUNCTION owned_profile(p_owner uuid, p_kind text, p_identifier uuid)
RETURNS profiles LANGUAGE plpgsql SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE p profiles;
BEGIN
    PERFORM profile_role(p_owner, p_kind);
    SELECT * INTO p FROM profiles WHERE identifier=p_identifier AND kind=p_kind;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Profile not found' USING ERRCODE='P0002';
    END IF;
    IF p.owner_identifier <> p_owner THEN
        RAISE EXCEPTION 'Forbidden' USING ERRCODE='42501';
    END IF;
    RETURN p;
END $$;

CREATE FUNCTION read_profile(p_owner uuid, p_kind text, p_identifier uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE p profiles;
BEGIN
    p := owned_profile(p_owner, p_kind, p_identifier);
    RETURN jsonb_build_object('identifier', p.identifier, 'name', p.name);
END $$;

CREATE FUNCTION rename_profile(p_owner uuid, p_kind text, p_identifier uuid, p_name text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE p profiles;
BEGIN
    PERFORM pg_advisory_xact_lock(195730);
    p := owned_profile(p_owner, p_kind, p_identifier);
    UPDATE profiles SET name=btrim(p_name) WHERE identifier=p.identifier RETURNING * INTO p;
    RETURN jsonb_build_object('identifier', p.identifier, 'name', p.name);
END $$;

CREATE FUNCTION associate_roster_member(p_owner uuid, p_team uuid, p_rider uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE rider profiles; created boolean;
BEGIN
    PERFORM pg_advisory_xact_lock(195730);
    PERFORM owned_profile(p_owner, 'teams', p_team);
    rider := owned_profile(p_owner, 'riders', p_rider);
    PERFORM identifier FROM profiles WHERE identifier IN (p_team, p_rider)
        ORDER BY identifier FOR UPDATE;
    INSERT INTO roster_memberships (team_identifier, rider_identifier)
        VALUES (p_team, p_rider) ON CONFLICT (team_identifier, rider_identifier) DO NOTHING;
    created := FOUND;
    RETURN jsonb_build_object('created', created, 'rider',
        jsonb_build_object('identifier', rider.identifier, 'name', rider.name));
END $$;

CREATE FUNCTION list_roster_members(p_owner uuid, p_team uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
BEGIN
    PERFORM owned_profile(p_owner, 'teams', p_team);
    RETURN (SELECT coalesce(jsonb_agg(jsonb_build_object('identifier', p.identifier, 'name', p.name)
        ORDER BY lower(p.name), p.identifier), '[]'::jsonb)
        FROM roster_memberships m JOIN profiles p ON p.identifier=m.rider_identifier
        WHERE m.team_identifier=p_team);
END $$;

REVOKE ALL ON FUNCTION owned_profile(uuid,text,uuid), read_profile(uuid,text,uuid),
    rename_profile(uuid,text,uuid,text), associate_roster_member(uuid,uuid,uuid),
    list_roster_members(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION read_profile(uuid,text,uuid), rename_profile(uuid,text,uuid,text),
    associate_roster_member(uuid,uuid,uuid), list_roster_members(uuid,uuid) TO bicycle_runtime;
RESET ROLE;
