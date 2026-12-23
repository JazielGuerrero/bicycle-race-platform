from datetime import datetime, timedelta, timezone, time
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from bicycle_backend.shared.actors import current_actor, require_role
from bicycle_backend.shared.http import body, response
from .ports import Profiles
from .types import Name, Registration, Selection, EntryPatch, Reentry


def deadline(edition):
    start = datetime.fromisoformat(edition["scheduled_start"])
    date = start.astimezone(ZoneInfo(edition["setup"]["time_zone"])).date()
    return datetime.combine(date - timedelta(days=14), time.min, timezone.utc)


def frozen(edition, now):
    return edition["final_state"] is not None or now >= deadline(edition)


def normalized_name(name):
    name = name.strip()
    if not name:
        raise HTTPException(422, "Invalid fields")
    return name


def summary(profile):
    return {k: profile[k] for k in ("identifier", "name")}


def sort_profiles(items):
    return sorted(items, key=lambda p: (p["name"].lower(), p["identifier"]))


def owned_profile(query, actor, kind, identifier):
    p = query("profile_by_id", identifier)
    if p is None or p["kind"] != kind:
        raise HTTPException(404, "Profile not found")
    if p["owner_identifier"] != actor["identifier"]:
        raise HTTPException(403, "Forbidden")
    return p


def owned_entry(query, actor, identifier):
    entry = query("entry_by_id", identifier)
    if entry is None:
        raise HTTPException(404, "Entry not found")
    if entry["representative_user_identifier"] != actor["identifier"]:
        raise HTTPException(403, "Forbidden")
    return entry


def conflicts(query, edition, entry_id, riders):
    own = (
        {
            r["rider_identifier"]: r["rider_name"]
            for r in query("entry_riders_by_entry", entry_id)
        }
        if entry_id
        else {}
    )
    messages = []
    for rider in riders:
        for selection in query("entry_riders_by_rider", rider):
            other = query("entry_by_id", selection["entry_identifier"])
            if other["identifier"] == entry_id or other["status"] != "participating":
                continue
            other_edition = query("edition_by_id", other["edition_identifier"])
            if other_edition["final_state"] == "cancelled":
                continue
            if other_edition["identifier"] == edition["identifier"] or (
                datetime.fromisoformat(other_edition["scheduled_start"])
                <= datetime.fromisoformat(edition["scheduled_end"])
                and datetime.fromisoformat(other_edition["scheduled_end"])
                >= datetime.fromisoformat(edition["scheduled_start"])
            ):
                name = own.get(rider) or query("profile_by_id", rider)["name"]
                messages.append(
                    f"{name} has a scheduling conflict with {other_edition['name']}"
                )
    return sorted(messages)


def entry_summary(query, entry):
    edition = query("edition_by_id", entry["edition_identifier"])
    selections = query("entry_riders_by_entry", entry["identifier"])
    riders = [
        dict(identifier=r["rider_identifier"], name=r["rider_name"]) for r in selections
    ]
    data = {
        key: entry[key]
        for key in (
            "identifier",
            "edition_identifier",
            "team_identifier",
            "representative_user_identifier",
            "status",
        )
    }
    data.update(
        team={"identifier": entry["team_identifier"], "name": entry["team_name"]},
        selected_riders=sort_profiles(riders),
        details_frozen=frozen(edition, query("decision_clock")),
        scheduling_conflicts=(
            conflicts(
                query, edition, entry["identifier"], [r["identifier"] for r in riders]
            )
            if entry["status"] == "participating"
            and edition["final_state"] != "cancelled"
            else []
        ),
    )
    return data


class ParticipationController:
    def __init__(self, store: Profiles):
        self.store = store

    def create(self, actor, kind, name):
        name = normalized_name(name)
        with self.store.transaction() as query:
            query("acquire_lock", 195730)
            return summary(query("insert_profile", actor["identifier"], kind, name))

    def list(self, actor, kind):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            return [
                summary(p)
                for p in sort_profiles(
                    query("profiles_by_owner", actor["identifier"], kind)
                )
            ]

    def read(self, actor, kind, identifier):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            return summary(owned_profile(query, actor, kind, identifier))

    def rename(self, actor, kind, identifier, name):
        name = normalized_name(name)
        with self.store.transaction() as query:
            query("acquire_lock", 195730)
            p = owned_profile(query, actor, kind, identifier)
            now = query("decision_clock")
            if kind == "teams":
                for entry in query("entries_by_team", identifier):
                    edition = query("edition_by_id", entry["edition_identifier"])
                    if not frozen(edition, now):
                        query(
                            "update_entry", entry["identifier"], entry["status"], name
                        )
            else:
                for rider in query("entry_riders_by_rider", identifier):
                    entry = query("entry_by_id", rider["entry_identifier"])
                    edition = query("edition_by_id", entry["edition_identifier"])
                    if not frozen(edition, now):
                        query(
                            "update_rider_name", entry["identifier"], identifier, name
                        )
            return summary(query("update_profile", p["identifier"], name))

    def associate(self, actor, team, rider):
        with self.store.transaction() as query:
            query("acquire_lock", 195730)
            owned_profile(query, actor, "teams", team)
            p = owned_profile(query, actor, "riders", rider)
            created = query("insert_membership", team, rider) is not None
            return {"created": created, "rider": summary(p)}

    def roster(self, actor, team):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            owned_profile(query, actor, "teams", team)
            return sort_profiles(
                [
                    summary(query("profile_by_id", m["rider_identifier"]))
                    for m in query("memberships_by_team", team)
                ]
            )

    def owned_entries(self, actor):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            return self.summaries(query, query("entries_by_owner", actor["identifier"]))

    def edition_entries(self, actor, identifier):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            edition = query("edition_by_id", identifier)
            if (
                not edition
                or not edition["published_at"]
                and edition["owner_identifier"] != actor["identifier"]
            ):
                raise HTTPException(404, "Edition not found")
            if edition["owner_identifier"] != actor["identifier"]:
                raise HTTPException(403, "Forbidden")
            return self.summaries(query, query("entries_by_edition", identifier))

    @staticmethod
    def summaries(query, entries):
        return [
            entry_summary(query, e)
            for e in sorted(
                entries, key=lambda e: (e["team_name"].lower(), e["identifier"])
            )
        ]

    def read_entry(self, actor, identifier):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            entry = query("entry_by_id", identifier)
            if not entry:
                raise HTTPException(404, "Entry not found")
            edition = query("edition_by_id", entry["edition_identifier"])
            if actor["identifier"] not in (
                entry["representative_user_identifier"],
                edition["owner_identifier"],
            ):
                raise HTTPException(403, "Forbidden")
            return entry_summary(query, entry)

    def register_entry(self, actor, edition, team, riders):
        with self.store.transaction() as query:
            query("acquire_lock", 195730)
            return self.save(query, actor, str(edition), team, None, riders)

    def replace_selection(self, actor, identifier, riders):
        with self.store.transaction() as query:
            query("acquire_lock", 195730)
            entry = owned_entry(query, actor, identifier)
            return self.save(
                query,
                actor,
                entry["edition_identifier"],
                entry["team_identifier"],
                entry,
                riders,
            )

    def patch_entry(self, actor, identifier, status, riders):
        with self.store.transaction() as query:
            query("acquire_lock", 195730)
            entry = owned_entry(query, actor, identifier)
            if status == "participating":
                return self.save(
                    query,
                    actor,
                    entry["edition_identifier"],
                    entry["team_identifier"],
                    entry,
                    riders,
                    True,
                )
            edition = query("edition_by_id", entry["edition_identifier"])
            now = query("decision_clock")
            if (
                entry["status"] != "participating"
                or edition["final_state"]
                or now >= datetime.fromisoformat(edition["scheduled_start"])
            ):
                raise HTTPException(409, "Withdrawal unavailable")
            status = "withdraw" if now <= deadline(edition) else "disqualified"
            entry = query("update_entry", identifier, status, entry["team_name"])
            return entry_summary(query, entry)

    def save(self, query, actor, edition_id, team_id, entry, riders, reentry=False):
        edition = query("edition_by_id", edition_id)
        if not edition or not edition["published_at"]:
            raise HTTPException(404, "Edition not found")
        team = owned_profile(query, actor, "teams", team_id)
        if frozen(edition, query("decision_clock")):
            raise HTTPException(409, "Edition not open for registration")
        entries = query("entries_by_edition", edition_id)
        if entry is None and any(e["team_identifier"] == team_id for e in entries):
            raise HTTPException(409, "Team already has an entry")
        if entry and entry["status"] != ("withdraw" if reentry else "participating"):
            raise HTTPException(409, "Entry is inactive")
        setup = edition["setup"]
        if (entry is None or reentry) and sum(
            e["status"] == "participating" for e in entries
        ) >= setup["max_teams"]:
            raise HTTPException(409, "Edition capacity reached")
        roster = {m["rider_identifier"] for m in query("memberships_by_team", team_id)}
        if (
            not riders
            or not setup["min_riders_per_team"]
            <= len(riders)
            <= setup["max_riders_per_team"]
            or len(set(riders)) != len(riders)
            or not set(riders) <= roster
        ):
            raise HTTPException(422, "Invalid Rider selection")
        profiles = [query("profile_by_id", rider) for rider in riders]
        if any(p["owner_identifier"] != actor["identifier"] for p in profiles):
            raise HTTPException(422, "Invalid Rider selection")
        messages = conflicts(
            query, edition, entry["identifier"] if entry else None, riders
        )
        if messages:
            raise HTTPException(409, messages[0])
        if entry is None:
            entry = query(
                "insert_entry",
                edition_id,
                team_id,
                actor["identifier"],
                team["name"],
                "participating",
            )
        else:
            if reentry:
                entry = query(
                    "update_entry", entry["identifier"], "participating", team["name"]
                )
            query("delete_entry_riders", entry["identifier"])
        for profile in profiles:
            query(
                "insert_entry_rider",
                entry["identifier"],
                profile["identifier"],
                profile["name"],
            )
        return entry_summary(query, entry)


router = APIRouter()


def profiles(request: Request) -> ParticipationController:
    return ParticipationController(request.app.state.participation_profiles)


def authorized(actor=Depends(current_actor)):
    require_role(actor, "team_lead")
    return actor


@router.post("/teams", status_code=201)
async def create_teams(
    request: Request,
    actor=Depends(authorized),
    store: ParticipationController = Depends(profiles),
):
    details = await body(request, Name)
    data = await run_in_threadpool(store.create, actor, "teams", details.name)
    return response(
        data,
        201,
        Location=f"/api/v1/teams/{data['identifier']}",
        **{"Cache-Control": "no-store"},
    )


@router.get("/me/teams")
def list_teams(
    actor=Depends(authorized), store: ParticipationController = Depends(profiles)
):
    return response(store.list(actor, "teams"), **{"Cache-Control": "no-store"})


@router.post("/riders", status_code=201)
async def create_riders(
    request: Request,
    actor=Depends(authorized),
    store: ParticipationController = Depends(profiles),
):
    details = await body(request, Name)
    data = await run_in_threadpool(store.create, actor, "riders", details.name)
    return response(
        data,
        201,
        Location=f"/api/v1/riders/{data['identifier']}",
        **{"Cache-Control": "no-store"},
    )


@router.get("/me/riders")
def list_riders(
    actor=Depends(authorized), store: ParticipationController = Depends(profiles)
):
    return response(store.list(actor, "riders"), **{"Cache-Control": "no-store"})


def profile_identifier(value: str) -> UUID:
    try:
        identifier = UUID(value)
    except ValueError:
        raise HTTPException(404, "Profile not found")
    if str(identifier) != value:
        raise HTTPException(404, "Profile not found")
    return identifier


@router.get("/teams/{team_identifier}")
def read_team(
    team_identifier: str,
    actor=Depends(authorized),
    store: ParticipationController = Depends(profiles),
):
    return response(
        store.read(actor, "teams", profile_identifier(team_identifier)),
        **{"Cache-Control": "no-store"},
    )


@router.patch("/teams/{team_identifier}")
async def rename_team(
    team_identifier: str,
    request: Request,
    actor=Depends(authorized),
    store: ParticipationController = Depends(profiles),
):
    details = await body(request, Name, "application/merge-patch+json")
    data = await run_in_threadpool(
        store.rename, actor, "teams", profile_identifier(team_identifier), details.name
    )
    return response(data, **{"Cache-Control": "no-store"})


@router.get("/riders/{rider_identifier}")
def read_rider(
    rider_identifier: str,
    actor=Depends(authorized),
    store: ParticipationController = Depends(profiles),
):
    return response(
        store.read(actor, "riders", profile_identifier(rider_identifier)),
        **{"Cache-Control": "no-store"},
    )


@router.patch("/riders/{rider_identifier}")
async def rename_rider(
    rider_identifier: str,
    request: Request,
    actor=Depends(authorized),
    store: ParticipationController = Depends(profiles),
):
    details = await body(request, Name, "application/merge-patch+json")
    data = await run_in_threadpool(
        store.rename,
        actor,
        "riders",
        profile_identifier(rider_identifier),
        details.name,
    )
    return response(data, **{"Cache-Control": "no-store"})


@router.put("/teams/{team_identifier}/roster-memberships/{rider_identifier}")
def associate_rider(
    team_identifier: str,
    rider_identifier: str,
    actor=Depends(authorized),
    store: ParticipationController = Depends(profiles),
):
    membership = store.associate(
        actor, profile_identifier(team_identifier), profile_identifier(rider_identifier)
    )
    headers = {"Cache-Control": "no-store"}
    if membership["created"]:
        headers["Location"] = (
            f"/api/v1/teams/{team_identifier}/roster-memberships/{rider_identifier}"
        )
    return response(
        membership["rider"], 201 if membership["created"] else 200, **headers
    )


@router.get("/teams/{team_identifier}/roster-memberships")
def read_roster(
    team_identifier: str,
    actor=Depends(authorized),
    store: ParticipationController = Depends(profiles),
):
    return response(
        store.roster(actor, profile_identifier(team_identifier)),
        **{"Cache-Control": "no-store"},
    )


@router.get("/me/entries")
def owned_entries(
    actor=Depends(authorized), store: ParticipationController = Depends(profiles)
):
    return response(store.owned_entries(actor), **{"Cache-Control": "no-store"})


@router.get("/editions/{edition_identifier}/entries")
def edition_entries(
    edition_identifier: str,
    actor=Depends(current_actor),
    store: ParticipationController = Depends(profiles),
):
    require_role(actor, "organiser")
    return response(
        store.edition_entries(actor, profile_identifier(edition_identifier)),
        **{"Cache-Control": "no-store"},
    )


@router.post("/editions/{edition_identifier}/entries", status_code=201)
async def register_entry(
    edition_identifier: str,
    request: Request,
    actor=Depends(authorized),
    store: ParticipationController = Depends(profiles),
):
    details = await body(request, Registration)
    data = await run_in_threadpool(
        store.register_entry,
        actor,
        profile_identifier(edition_identifier),
        details.team_identifier,
        details.selected_rider_identifiers,
    )
    return response(
        data,
        201,
        Location=f"/api/v1/entries/{data['identifier']}",
        **{"Cache-Control": "no-store"},
    )


@router.get("/entries/{entry_identifier}")
def read_entry(
    entry_identifier: str,
    actor=Depends(current_actor),
    store: ParticipationController = Depends(profiles),
):
    return response(
        store.read_entry(actor, profile_identifier(entry_identifier)),
        **{"Cache-Control": "no-store"},
    )


@router.put("/entries/{entry_identifier}/selection")
async def replace_selection(
    entry_identifier: str,
    request: Request,
    actor=Depends(authorized),
    store: ParticipationController = Depends(profiles),
):
    details = await body(request, Selection)
    data = await run_in_threadpool(
        store.replace_selection,
        actor,
        profile_identifier(entry_identifier),
        details.selected_rider_identifiers,
    )
    return response(data, **{"Cache-Control": "no-store"})


@router.patch("/entries/{entry_identifier}")
async def patch_entry(
    entry_identifier: str,
    request: Request,
    actor=Depends(authorized),
    store: ParticipationController = Depends(profiles),
):
    details = (await body(request, EntryPatch, "application/merge-patch+json")).root
    riders = (
        details.selected_rider_identifiers if isinstance(details, Reentry) else None
    )
    data = await run_in_threadpool(
        store.patch_entry,
        actor,
        profile_identifier(entry_identifier),
        details.status,
        riders,
    )
    return response(data, **{"Cache-Control": "no-store"})
