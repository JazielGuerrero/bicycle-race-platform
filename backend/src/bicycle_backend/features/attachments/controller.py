from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from bicycle_backend.shared.actors import current_actor, optional_actor, require_role
from bicycle_backend.shared.documents import multipart
from bicycle_backend.shared.http import resource_identifier, response
from .ports import ResultsDocuments, SetupDocuments


class DocumentController:
    def __init__(self, store: SetupDocuments | ResultsDocuments, results: bool):
        self.store = store
        self.results = results

    def records(self, query, identifier):
        if self.results:
            race = query("race_by_id", identifier)
            edition = (
                query("edition_by_id", race["edition_identifier"]) if race else None
            )
            document = race["results_document_identifier"] if race else None
        else:
            edition = query("edition_by_id", identifier)
            document = edition["setup_document_identifier"] if edition else None
        return edition, document

    def metadata(self, attachment, identifier):
        href = (
            f"/api/v1/races/{identifier}/results-document"
            if self.results
            else f"/api/v1/editions/{identifier}/setup-document"
        )
        return {
            "identifier": attachment["identifier"],
            "filename": attachment["filename"],
            "size_bytes": attachment["size_bytes"],
            "media_type": "application/pdf",
            "href": href,
        }

    def download(self, actor, identifier):
        with self.store.transaction() as query:
            query("acquire_shared_lock", 195730)
            edition, document = self.records(query, identifier)
            visible = edition and (
                (actor and edition["owner_identifier"] == actor["identifier"])
                or (
                    edition["final_state"] == "completed"
                    if self.results
                    else edition["published_at"] is not None
                )
            )
            if not visible or not document:
                raise HTTPException(404, "Document not found")
            return self.store.files.download(
                self.metadata(query("attachment_by_id", document), identifier)
            )

    def replace(self, actor, identifier, filename, content):
        document = self.store.files.save(content)
        with self.store.transaction() as query:
            query("acquire_lock", 195730)
            edition, previous = self.records(query, identifier)
            if not edition:
                raise HTTPException(
                    404, "Race not found" if self.results else "Edition not found"
                )
            if edition["owner_identifier"] != actor["identifier"]:
                raise HTTPException(403, "Forbidden")
            if self.results:
                if (
                    not edition["published_at"]
                    or edition["final_state"]
                    or query("decision_clock")
                    <= datetime.fromisoformat(edition["scheduled_start"])
                ):
                    raise HTTPException(409, "Results document preparation unavailable")
            elif edition["published_at"] or edition["final_state"]:
                raise HTTPException(409, "Edition setup is locked")
            attachment = query(
                "insert_attachment",
                document,
                actor["identifier"],
                filename,
                len(content),
            )
            query(
                "update_results_document" if self.results else "update_setup_document",
                identifier,
                document,
            )
            if previous:
                query("delete_attachment", previous)
            item = self.metadata(attachment, identifier)
            return {"created": previous is None, "item": item} if self.results else item


router = APIRouter()


def documents(request: Request) -> DocumentController:
    return DocumentController(request.app.state.setup_documents, False)


def authorized(actor=Depends(current_actor)):
    require_role(actor, "organiser")
    return actor


@router.get("/editions/{edition_identifier}/setup-document")
def download(
    edition_identifier: str, actor=Depends(optional_actor), store=Depends(documents)
):
    return store.download(actor, resource_identifier(edition_identifier))


@router.put("/editions/{edition_identifier}/setup-document")
async def replace(
    edition_identifier: str,
    request: Request,
    actor=Depends(authorized),
    store=Depends(documents),
):
    filename, content, _ = await multipart(request, "file")
    data = await run_in_threadpool(
        store.replace, actor, resource_identifier(edition_identifier), filename, content
    )
    return response(data, **{"Cache-Control": "no-store"})


def results_documents(request: Request) -> DocumentController:
    return DocumentController(request.app.state.results_documents, True)


@router.get("/races/{race_identifier}/results-document")
def download_results(
    race_identifier: str,
    actor=Depends(optional_actor),
    store=Depends(results_documents),
):
    return store.download(actor, resource_identifier(race_identifier))


@router.put("/races/{race_identifier}/results-document")
async def replace_results(
    race_identifier: str,
    request: Request,
    actor=Depends(authorized),
    store=Depends(results_documents),
):
    filename, content, _ = await multipart(request, "file")
    data = await run_in_threadpool(
        store.replace, actor, resource_identifier(race_identifier), filename, content
    )
    headers = {"Cache-Control": "no-store"}
    if data["created"]:
        headers["Location"] = data["item"]["href"]
    return response(data["item"], 201 if data["created"] else 200, **headers)
