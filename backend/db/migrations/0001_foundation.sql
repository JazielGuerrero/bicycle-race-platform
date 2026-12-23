CREATE SCHEMA bicycle AUTHORIZATION bicycle_owner;
SET ROLE bicycle_owner;
SET search_path = bicycle, pg_catalog, pg_temp;
CREATE TABLE users (
    identifier uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL CHECK (btrim(name) <> ''),
    email text NOT NULL UNIQUE CHECK (email = lower(btrim(email))),
    password_hash text NOT NULL,
    role text NOT NULL CHECK (role IN ('organiser', 'team_lead'))
);
CREATE TABLE sign_in_failures (
    identifier uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email text NOT NULL,
    address text NOT NULL,
    failed_at timestamptz NOT NULL
);
CREATE INDEX sign_in_pair ON sign_in_failures (email, address, failed_at);
CREATE TABLE profiles (
    identifier uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_identifier uuid NOT NULL REFERENCES users(identifier),
    kind text NOT NULL CHECK (kind IN ('organisers', 'teams', 'riders')),
    name text NOT NULL CHECK (btrim(name) <> '')
);
CREATE FUNCTION decision_clock() RETURNS timestamptz
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp
AS $$ SELECT clock_timestamp() $$;
CREATE FUNCTION user_summary(u users) RETURNS jsonb
LANGUAGE sql STABLE SET search_path = bicycle, pg_catalog, pg_temp
AS $$ SELECT jsonb_build_object('identifier', u.identifier, 'name', u.name, 'role', u.role) $$;
CREATE FUNCTION register_user(p_name text, p_email text, p_hash text, p_role text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE u users;
BEGIN
    INSERT INTO users(name,email,password_hash,role)
    VALUES (btrim(p_name), lower(btrim(p_email)), p_hash, p_role) RETURNING * INTO u;
    RETURN user_summary(u);
END $$;
CREATE FUNCTION resolve_user(p_id uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp
AS $$ SELECT user_summary(u) FROM users u WHERE identifier = p_id $$;
CREATE FUNCTION begin_sign_in(p_email text, p_address text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE now_at timestamptz; u users;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(p_email || chr(31) || p_address, 0));
    now_at := decision_clock();
    DELETE FROM sign_in_failures WHERE email=p_email AND address=p_address
        AND failed_at <= now_at - interval '60 seconds';
    IF (SELECT count(*) FROM sign_in_failures WHERE email=p_email AND address=p_address) >= 10 THEN
        RETURN jsonb_build_object('throttled', true);
    END IF;
    SELECT * INTO u FROM users WHERE email=p_email;
    RETURN jsonb_build_object('throttled', false, 'user', CASE WHEN u.identifier IS NOT NULL THEN user_summary(u) END,
        'password_hash', u.password_hash);
END $$;
CREATE FUNCTION fail_sign_in(p_email text, p_address text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp
AS $$ INSERT INTO sign_in_failures(email,address,failed_at) VALUES (p_email,p_address,decision_clock()) $$;
CREATE FUNCTION profile_role(p_id uuid, p_kind text) RETURNS void
LANGUAGE plpgsql SET search_path = bicycle, pg_catalog, pg_temp AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM users WHERE identifier=p_id AND
        ((role='organiser' AND p_kind='organisers') OR (role='team_lead' AND p_kind IN ('teams','riders')))) THEN
        RAISE EXCEPTION 'Forbidden' USING ERRCODE='42501';
    END IF;
END $$;
CREATE FUNCTION create_profile(p_id uuid, p_kind text, p_name text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
DECLARE p profiles;
BEGIN
    PERFORM profile_role(p_id,p_kind);
    INSERT INTO profiles(owner_identifier,kind,name) VALUES(p_id,p_kind,btrim(p_name)) RETURNING * INTO p;
    RETURN jsonb_build_object('identifier',p.identifier,'name',p.name);
END $$;
CREATE FUNCTION list_profiles(p_id uuid, p_kind text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp AS $$
BEGIN
    PERFORM profile_role(p_id,p_kind);
    RETURN (SELECT coalesce(jsonb_agg(jsonb_build_object('identifier',identifier,'name',name)
        ORDER BY lower(name),identifier), '[]'::jsonb) FROM profiles WHERE owner_identifier=p_id AND kind=p_kind);
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA bicycle FROM PUBLIC;
REVOKE ALL ON SCHEMA bicycle FROM PUBLIC;
GRANT USAGE ON SCHEMA bicycle TO bicycle_runtime;
GRANT EXECUTE ON FUNCTION decision_clock(), register_user(text,text,text,text), resolve_user(uuid),
    begin_sign_in(text,text), fail_sign_in(text,text), create_profile(uuid,text,text), list_profiles(uuid,text)
    TO bicycle_runtime;
RESET ROLE;
