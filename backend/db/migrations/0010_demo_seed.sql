SET ROLE bicycle_owner;
SET search_path = bicycle, pg_catalog, pg_temp;

CREATE TABLE demo_seed_marker (singleton boolean PRIMARY KEY CHECK (singleton));

CREATE FUNCTION demo_seed_needed() RETURNS boolean
LANGUAGE plpgsql SET search_path = bicycle, pg_catalog, pg_temp AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(195731);
    RETURN NOT EXISTS (SELECT 1 FROM demo_seed_marker);
END $$;

CREATE FUNCTION initialize_demo(p_password_hash text, p_documents jsonb) RETURNS void
LANGUAGE plpgsql SET search_path = bicycle, pg_catalog, pg_temp SET timezone = 'UTC' AS $$
DECLARE
    jane uuid; john uuid; alex uuid; organiser uuid; blue uuid; cedar uuid;
    rider uuid; edition_id uuid; race_id uuid; entry_id uuid;
    team_id uuid; lead_id uuid; team_title text; start_at timestamptz;
    publication_at timestamptz; final_status text; setup_data jsonb;
    anchor timestamptz := date_trunc('day', clock_timestamp());
    spec record; attachment jsonb;
BEGIN
    IF NOT demo_seed_needed() THEN RETURN; END IF;
    jane := (register_user('Jane Doe','jane@example.test',p_password_hash,'organiser')->>'identifier')::uuid;
    john := (register_user('John Doe','john@example.test',p_password_hash,'team_lead')->>'identifier')::uuid;
    alex := (register_user('Alex Doe','alex@example.test',p_password_hash,'team_lead')->>'identifier')::uuid;
    organiser := (create_profile(jane,'organisers','Sky Events')->>'identifier')::uuid;
    blue := (create_profile(john,'teams','Blue Heron Cycling')->>'identifier')::uuid;
    cedar := (create_profile(alex,'teams','Cedar Wheel Club')->>'identifier')::uuid;
    FOR spec IN SELECT * FROM (VALUES (john,blue,'Morgan Doe'),(john,blue,'Zoe Doe'),
                                       (alex,cedar,'Aaron Doe'),(alex,cedar,'Casey Doe')) AS r(lead_id,team_id,rider_name)
    LOOP
        rider := (create_profile(spec.lead_id,'riders',spec.rider_name)->>'identifier')::uuid;
        INSERT INTO roster_memberships(team_identifier,rider_identifier) VALUES(spec.team_id,rider);
    END LOOP;
    FOR spec IN SELECT * FROM (VALUES
        ('Sky Circuit draft',30,'draft'),('Sky Circuit future',45,'planned'),
        ('Sky Circuit preparation',-1,'confirmed'),('Sky Circuit results',-5,'completed'),
        ('Sky Circuit public cancellation',60,'public_cancelled'),
        ('Sky Circuit private cancellation',75,'private_cancelled')) AS e(name,days,state)
    LOOP
        attachment := p_documents->spec.state;
        INSERT INTO attachments VALUES((attachment->>'identifier')::uuid,jane,'sky-setup.pdf',(attachment->>'size')::integer);
        start_at := anchor + make_interval(days=>spec.days,hours=>9);
        publication_at := CASE WHEN spec.state IN ('draft','private_cancelled') THEN NULL
            ELSE least(anchor,start_at-interval '22 days') END;
        final_status := CASE WHEN spec.state='completed' THEN 'completed'
            WHEN spec.state IN ('public_cancelled','private_cancelled') THEN 'cancelled' END;
        setup_data := jsonb_build_object('edition_year',extract(year FROM start_at)::integer,
            'responsible_organiser_identifier',organiser,'time_zone','UTC',
            'scheduled_start',start_at,'scheduled_end',start_at+interval '8 hours',
            'min_teams',1,'max_teams',8,'min_riders_per_team',1,'max_riders_per_team',3);
        IF publication_at IS NOT NULL THEN
            setup_data := setup_data || jsonb_build_object('published_organiser',
                jsonb_build_object('identifier',organiser,'name','Sky Events'));
        END IF;
        INSERT INTO editions(owner_identifier,name,setup_document_identifier,setup,scheduled_start,scheduled_end,published_at,final_state)
        VALUES(jane,spec.name,(attachment->>'identifier')::uuid,setup_data,start_at,start_at+interval '8 hours',publication_at,final_status)
        RETURNING identifier INTO edition_id;
        INSERT INTO races(edition_identifier,route_text) VALUES(edition_id,'Sky Square to Cedar Park') RETURNING identifier INTO race_id;
        IF spec.state IN ('confirmed','completed') THEN
            FOREACH team_id IN ARRAY ARRAY[blue,cedar] LOOP
                SELECT owner_identifier,name INTO lead_id,team_title FROM profiles WHERE identifier=team_id;
                INSERT INTO entries(edition_identifier,team_identifier,representative_user_identifier,team_name)
                VALUES(edition_id,team_id,lead_id,team_title) RETURNING identifier INTO entry_id;
                INSERT INTO entry_riders SELECT entry_id,p.identifier,p.name FROM roster_memberships m
                    JOIN profiles p ON p.identifier=m.rider_identifier WHERE m.team_identifier=team_id;
                IF spec.state='completed' THEN
                    IF team_id=blue THEN
                        INSERT INTO team_results(entry_identifier,outcome,position,duration_seconds) VALUES(entry_id,'finished',1,7200);
                    ELSE
                        INSERT INTO team_results(entry_identifier,outcome) VALUES(entry_id,'did_not_finish');
                    END IF;
                END IF;
            END LOOP;
        END IF;
        IF spec.state='completed' THEN
            attachment := p_documents->'results';
            INSERT INTO attachments VALUES((attachment->>'identifier')::uuid,jane,'sky-results.pdf',(attachment->>'size')::integer);
            UPDATE races SET results_document_identifier=(attachment->>'identifier')::uuid WHERE identifier=race_id;
        END IF;
    END LOOP;
    INSERT INTO demo_seed_marker VALUES(true);
END $$;

REVOKE ALL ON FUNCTION demo_seed_needed(), initialize_demo(text,jsonb) FROM PUBLIC;
RESET ROLE;
