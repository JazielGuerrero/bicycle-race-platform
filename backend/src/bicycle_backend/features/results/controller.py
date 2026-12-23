from datetime import datetime, timedelta, timezone, time
from decimal import Decimal
import re
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from bicycle_backend.shared.actors import current_actor, optional_actor, require_role
from bicycle_backend.shared.http import body, resource_identifier, response
from .ports import Results
from .types import Result


def result_summary(entry, result):
    item = {
        "entry_identifier": entry["identifier"],
        "team": {"identifier": entry["team_identifier"], "name": entry["team_name"]},
        "outcome": result["outcome"],
    }
    if result["outcome"] == "finished":
        item.update(
            position=int(result["position"]),
            duration_seconds=str(result["duration_seconds"]),
        )
    return item


def race_records(query, race_id):
    race = query("race_by_id", race_id)
    if not race:
        raise HTTPException(404, "Race not found")
    return race, query("edition_by_id", race["edition_identifier"])


def visible(edition, actor):
    return (actor and actor["identifier"] == edition["owner_identifier"]) or edition[
        "final_state"
    ] == "completed"


class ResultsController:
    def __init__(self, store: Results):
        self.store = store

    def save(self, actor, race_id, entry_id, payload):
        if payload["outcome"] == "finished" and (
            payload["position"] <= 0
            or not re.fullmatch(r"[0-9]*[1-9][0-9]*", payload["duration_seconds"])
        ):
            raise HTTPException(422, "Invalid fields")
        with self.store.transaction() as query:
            query("acquire_lock", 195730)
            race, edition = race_records(query, race_id)
            if (
                not edition["published_at"]
                and edition["owner_identifier"] != actor["identifier"]
            ):
                raise HTTPException(404, "Race not found")
            if edition["owner_identifier"] != actor["identifier"]:
                raise HTTPException(403, "Forbidden")
            entry = query("entry_by_id", entry_id)
            if not entry or entry["edition_identifier"] != edition["identifier"]:
                raise HTTPException(404, "Entry not found")
            if (
                not edition["published_at"]
                or edition["final_state"]
                or query("decision_clock")
                <= datetime.fromisoformat(edition["scheduled_start"])
                or entry["status"] != "participating"
            ):
                raise HTTPException(409, "Result preparation unavailable")
            created = query("result_by_entry", entry_id) is None
            result = query(
                "upsert_result",
                entry_id,
                payload["outcome"],
                payload.get("position"),
                (
                    Decimal(payload["duration_seconds"])
                    if "duration_seconds" in payload
                    else None
                ),
            )
            return {"created": created, "item": result_summary(entry, result)}

    def read(self, actor, race_id, entry_id):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            race, edition = race_records(query, race_id)
            entry = query("entry_by_id", entry_id)
            result = query("result_by_entry", entry_id)
            if (
                not visible(edition, actor)
                or not entry
                or not result
                or entry["edition_identifier"] != edition["identifier"]
                or entry["status"] != "participating"
            ):
                raise HTTPException(404, "Result not found")
            return result_summary(entry, result)

    def collection(self, actor, race_id):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            race, edition = race_records(query, race_id)
            if not visible(edition, actor):
                raise HTTPException(404, "Race not found")
            items, missing = [], []
            for entry in query("entries_by_edition", edition["identifier"]):
                if entry["status"] != "participating":
                    continue
                result = query("result_by_entry", entry["identifier"])
                if result:
                    items.append(result_summary(entry, result))
                else:
                    missing.append(entry["identifier"])
            items.sort(
                key=lambda item: (
                    item["outcome"] != "finished",
                    item.get("position", 0),
                    item["entry_identifier"],
                )
            )
            doc = race["results_document_identifier"]
            data = {
                "race_identifier": race["identifier"],
                "published": edition["final_state"] == "completed",
                "items": items,
            }
            if doc:
                attachment = query("attachment_by_id", doc)
                data["results_document"] = {
                    "identifier": doc,
                    "filename": attachment["filename"],
                    "size_bytes": attachment["size_bytes"],
                    "media_type": "application/pdf",
                    "href": f"/api/v1/races/{race_id}/results-document",
                }
            if actor and actor["identifier"] == edition["owner_identifier"]:
                now = query("decision_clock")
                start = (
                    datetime.fromisoformat(edition["scheduled_start"])
                    if edition["scheduled_start"]
                    else None
                )
                passed = start is not None and now > start
                can_complete = False
                if edition["published_at"] and not edition["final_state"] and passed:
                    date = start.astimezone(
                        ZoneInfo(edition["setup"]["time_zone"])
                    ).date()
                    cutoff = datetime.combine(
                        date - timedelta(days=14), time.min, timezone.utc
                    )
                    can_complete = now >= cutoff and not missing and doc is not None
                data["completion_requirements"] = {
                    "start_has_passed": passed,
                    "missing_result_entry_identifiers": sorted(missing),
                    "results_document_present": doc is not None,
                    "can_complete": can_complete,
                }
            return data


router = APIRouter()


def results(request: Request) -> ResultsController:
    return ResultsController(request.app.state.results)


def authorized(actor=Depends(current_actor)):
    require_role(actor, "organiser")
    return actor


@router.put("/races/{race_identifier}/results/{entry_identifier}")
async def save_result(
    race_identifier: str,
    entry_identifier: str,
    request: Request,
    actor=Depends(authorized),
    store: ResultsController = Depends(results),
):
    payload = (await body(request, Result)).root.model_dump()
    saved = await run_in_threadpool(
        store.save,
        actor,
        resource_identifier(race_identifier),
        resource_identifier(entry_identifier),
        payload,
    )
    headers = {"Cache-Control": "no-store"}
    if saved["created"]:
        headers["Location"] = (
            f"/api/v1/races/{race_identifier}/results/{entry_identifier}"
        )
    return response(saved["item"], 201 if saved["created"] else 200, **headers)


@router.get("/races/{race_identifier}/results/{entry_identifier}")
def read_result(
    race_identifier: str,
    entry_identifier: str,
    actor=Depends(optional_actor),
    store: ResultsController = Depends(results),
):
    return response(
        store.read(
            actor,
            resource_identifier(race_identifier),
            resource_identifier(entry_identifier),
        ),
        **{"Cache-Control": "no-store"},
    )


@router.get("/races/{race_identifier}/results")
def read_results(
    race_identifier: str,
    actor=Depends(optional_actor),
    store: ResultsController = Depends(results),
):
    return response(
        store.collection(actor, resource_identifier(race_identifier)),
        **{"Cache-Control": "no-store"},
    )
