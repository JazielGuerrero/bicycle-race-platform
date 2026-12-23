from datetime import datetime, timedelta, timezone, time
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from bicycle_backend.shared.actors import current_actor, optional_actor, require_role
from bicycle_backend.shared.documents import multipart
from bicycle_backend.shared.http import body, resource_identifier, response
from .ports import Editions, Profiles
from .types import Name, SetupPatch


def normalized_name(name):
    name = name.strip()
    if not name:
        raise HTTPException(422, "Invalid fields")
    return name


def profile_summary(profile):
    return {key: profile[key] for key in ("identifier", "name")}


class ProfileController:
    def __init__(self, store: Profiles):
        self.store = store

    def create(self, actor, kind, name):
        name = normalized_name(name)
        with self.store.transaction() as query:
            query("acquire_lock", 195730)
            return profile_summary(
                query("insert_profile", actor["identifier"], kind, name)
            )

    def list(self, actor, kind):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            profiles = query("profiles_by_owner", actor["identifier"], kind)
            return [
                profile_summary(p)
                for p in sorted(
                    profiles, key=lambda p: (p["name"].lower(), p["identifier"])
                )
            ]


def deadline(edition):
    zone = edition["setup"].get("time_zone")
    start = edition["scheduled_start"]
    if zone and start:
        local_date = datetime.fromisoformat(start).astimezone(ZoneInfo(zone)).date()
        return datetime.combine(local_date - timedelta(days=14), time.min, timezone.utc)


def edition_summary(query, edition, actor):
    setup = edition["setup"]
    now = query("decision_clock")
    cutoff = deadline(edition)
    status = edition["final_state"] or (
        "draft"
        if edition["published_at"] is None
        else "confirmed" if now >= cutoff else "planned"
    )
    race = query("race_by_edition", edition["identifier"])
    attachment = query("attachment_by_id", edition["setup_document_identifier"])
    organiser = setup.get("published_organiser")
    if edition["published_at"] is None and setup.get(
        "responsible_organiser_identifier"
    ):
        organiser = profile_summary(
            query("profile_by_id", setup["responsible_organiser_identifier"])
        )
    data = {
        k: v
        for k, v in setup.items()
        if k
        not in (
            "responsible_organiser_identifier",
            "scheduled_start",
            "scheduled_end",
            "published_organiser",
        )
    }
    data.update(
        identifier=edition["identifier"],
        name=edition["name"],
        type="one_day",
        status=status,
        race={"identifier": race["identifier"], "route_text": race["route_text"]},
        setup_document={
            "identifier": attachment["identifier"],
            "filename": attachment["filename"],
            "size_bytes": attachment["size_bytes"],
            "media_type": "application/pdf",
            "href": f"/api/v1/editions/{edition['identifier']}/setup-document",
        },
        responsible_organiser=organiser,
        scheduled_start=edition["scheduled_start"],
        scheduled_end=edition["scheduled_end"],
        registration_deadline=cutoff.isoformat() if cutoff else None,
    )
    if actor and actor["identifier"] == edition["owner_identifier"]:
        data["owner_user_identifier"] = actor["identifier"]
    data["race"] = {k: v for k, v in data["race"].items() if v is not None}
    return {k: v for k, v in data.items() if v is not None}


class EditionController:
    def __init__(self, store: Editions):
        self.store = store

    def create(self, actor, name, filename, content):
        name = normalized_name(name)
        document = self.store.files.save(content)
        with self.store.transaction() as query:
            query("acquire_lock", 195730)
            query(
                "insert_attachment",
                document,
                actor["identifier"],
                filename,
                len(content),
            )
            edition = query("insert_edition", actor["identifier"], name, document)
            query("insert_race", edition["identifier"])
            return edition_summary(query, edition, actor)

    def list(self, actor, owned):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            editions = query("all_editions")
            visible = [
                e
                for e in editions
                if (
                    e["owner_identifier"] == actor["identifier"]
                    if owned
                    else e["published_at"] is not None
                )
            ]
            return [
                edition_summary(query, e, actor)
                for e in sorted(
                    visible,
                    key=lambda e: (
                        e["scheduled_start"] is None,
                        e["scheduled_start"] or "",
                        e["identifier"],
                    ),
                )
            ]

    def read(self, actor, identifier):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            edition = query("edition_by_id", identifier)
            if edition and (
                edition["published_at"] is not None
                or actor
                and edition["owner_identifier"] == actor["identifier"]
            ):
                return edition_summary(query, edition, actor)

    def patch(self, actor, identifier, changes):
        if "name" in changes and changes["name"] is None:
            raise HTTPException(422, "Invalid fields")
        if "status" in changes and (
            len(changes) != 1
            or changes["status"]
            not in {"draft", "planned", "confirmed", "completed", "cancelled"}
        ):
            raise HTTPException(422, "Invalid fields")
        with self.store.transaction() as query:
            query("acquire_lock", 195730)
            edition = query("edition_by_id", identifier)
            if edition is None:
                raise HTTPException(404, "Edition not found")
            if edition["owner_identifier"] != actor["identifier"]:
                raise HTTPException(403, "Forbidden")
            race = query("race_by_edition", identifier)
            setup = edition["setup"]
            now = query("decision_clock")
            if "status" in changes:
                if edition["final_state"]:
                    raise HTTPException(409, "Edition is final")
                status = changes["status"]
                if status == "cancelled":
                    edition["final_state"] = status
                elif status == "completed":
                    missing = any(
                        x["status"] == "participating"
                        and not query("result_by_entry", x["identifier"])
                        for x in query("entries_by_edition", identifier)
                    )
                    if (
                        not edition["published_at"]
                        or now < deadline(edition)
                        or now <= datetime.fromisoformat(edition["scheduled_start"])
                        or missing
                        or not race["results_document_identifier"]
                    ):
                        raise HTTPException(
                            409, "Edition completion requirements unmet"
                        )
                    if not self.store.files.available(
                        race["results_document_identifier"]
                    ):
                        raise RuntimeError("Ready results document unavailable")
                    edition["final_state"] = status
                elif status == "planned" and edition["published_at"] is None:
                    required = {
                        "edition_year",
                        "responsible_organiser_identifier",
                        "scheduled_start",
                        "scheduled_end",
                        "time_zone",
                        "min_teams",
                        "max_teams",
                        "min_riders_per_team",
                        "max_riders_per_team",
                    }
                    if not required <= setup.keys() or race["route_text"] is None:
                        raise HTTPException(422, "Incomplete Edition setup")
                    organiser = query(
                        "profile_by_id", setup["responsible_organiser_identifier"]
                    )
                    if (
                        not organiser
                        or organiser["owner_identifier"] != actor["identifier"]
                        or organiser["kind"] != "organisers"
                    ):
                        raise HTTPException(422, "Invalid responsible Organiser")
                    if now > deadline(edition) - timedelta(days=7):
                        raise HTTPException(409, "Publication cutoff passed")
                    edition["published_at"] = now
                    setup["published_organiser"] = profile_summary(organiser)
                else:
                    raise HTTPException(409, "Invalid transition")
            else:
                if edition["published_at"] or edition["final_state"]:
                    raise HTTPException(409, "Edition setup is locked")
                setup.update(
                    {
                        k: v
                        for k, v in changes.items()
                        if k not in ("name", "route_text")
                    }
                )
                setup = {k: v for k, v in setup.items() if v is not None}
                edition["setup"] = setup
                if "responsible_organiser_identifier" in setup:
                    organiser = query(
                        "profile_by_id", setup["responsible_organiser_identifier"]
                    )
                    if (
                        not organiser
                        or organiser["owner_identifier"] != actor["identifier"]
                        or organiser["kind"] != "organisers"
                    ):
                        raise HTTPException(422, "Invalid responsible Organiser")
                for low, high in (
                    ("min_teams", "max_teams"),
                    ("min_riders_per_team", "max_riders_per_team"),
                ):
                    if low in setup and high in setup and setup[low] > setup[high]:
                        raise HTTPException(422, "Minimum exceeds maximum")
                start, end = (
                    datetime.fromisoformat(setup[k]) if k in setup else None
                    for k in ("scheduled_start", "scheduled_end")
                )
                if start and end and start >= end:
                    raise HTTPException(422, "Invalid schedule")
                if "time_zone" in setup:
                    zone = ZoneInfo(setup["time_zone"])
                    for value in (start, end):
                        if (
                            value
                            and value.utcoffset() != value.astimezone(zone).utcoffset()
                        ):
                            raise HTTPException(
                                422, "Schedule offset disagrees with time zone"
                            )
                    if (
                        start
                        and end
                        and start.astimezone(zone).date() != end.astimezone(zone).date()
                    ):
                        raise HTTPException(422, "Schedule must be on one local date")
                edition["scheduled_start"], edition["scheduled_end"] = start, end
                edition["name"] = changes.get("name", edition["name"])
                if "route_text" in changes:
                    query("update_route", race["identifier"], changes["route_text"])
            edition = query(
                "update_edition",
                identifier,
                edition["name"],
                edition["setup"],
                edition["scheduled_start"],
                edition["scheduled_end"],
                edition["published_at"],
                edition["final_state"],
            )
            return edition_summary(query, edition, actor)


router = APIRouter()


def profiles(request: Request) -> ProfileController:
    return ProfileController(request.app.state.editions_profiles)


def authorized(actor=Depends(current_actor)):
    require_role(actor, "organiser")
    return actor


@router.post("/organisers", status_code=201)
async def create_organisers(
    request: Request,
    actor=Depends(authorized),
    store: ProfileController = Depends(profiles),
):
    details = await body(request, Name)
    data = await run_in_threadpool(store.create, actor, "organisers", details.name)
    return response(
        data,
        201,
        Location=f"/api/v1/organisers/{data['identifier']}",
        **{"Cache-Control": "no-store"},
    )


@router.get("/me/organisers")
def list_organisers(
    actor=Depends(authorized), store: ProfileController = Depends(profiles)
):
    return response(store.list(actor, "organisers"), **{"Cache-Control": "no-store"})


def editions(request: Request) -> EditionController:
    return EditionController(request.app.state.editions)


@router.post("/editions", status_code=201)
async def create_draft(
    request: Request, actor=Depends(authorized), store=Depends(editions)
):
    filename, content, fields = await multipart(request, "setup_document", ("name",))
    try:
        details = Name.model_validate(fields)
    except ValidationError:
        raise HTTPException(422, "Invalid name")
    data = await run_in_threadpool(store.create, actor, details.name, filename, content)
    return response(
        data,
        201,
        Location=f"/api/v1/editions/{data['identifier']}",
        **{"Cache-Control": "no-store"},
    )


@router.get("/editions")
def public_editions(store=Depends(editions)):
    return response(store.list(None, False))


@router.get("/me/editions")
def owned_editions(actor=Depends(authorized), store=Depends(editions)):
    return response(store.list(actor, True), **{"Cache-Control": "no-store"})


@router.get("/editions/{edition_identifier}")
def read_draft(
    edition_identifier: str, actor=Depends(optional_actor), store=Depends(editions)
):
    data = store.read(actor, resource_identifier(edition_identifier))
    if data is None:
        raise HTTPException(404, "Edition not found")
    return response(data, **{"Cache-Control": "no-store"})


@router.patch("/editions/{edition_identifier}")
async def patch_draft(
    edition_identifier: str,
    request: Request,
    actor=Depends(authorized),
    store=Depends(editions),
):
    details = await body(request, SetupPatch, "application/merge-patch+json")
    data = await run_in_threadpool(
        store.patch,
        actor,
        resource_identifier(edition_identifier),
        details.model_dump(exclude_unset=True),
    )
    return response(data, **{"Cache-Control": "no-store"})
