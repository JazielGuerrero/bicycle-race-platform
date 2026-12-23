"""Private PDF storage and multipart validation shared by document endpoints."""
from contextlib import contextmanager
import os
import time
from pathlib import Path
from uuid import UUID, uuid4
import re

from fastapi import HTTPException
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.responses import FileResponse

LIMIT = 10 * 1024 * 1024


class OversizedPDF(MultiPartException):
    pass


class PDFMultipartParser(MultiPartParser):
    def on_part_begin(self):
        super().on_part_begin()
        self.file_bytes = 0

    def on_part_data(self, data, start, end):
        if self._current_part.file is not None:
            self.file_bytes += end - start
            if self.file_bytes > LIMIT:
                raise OversizedPDF("PDF exceeds size limit")
        super().on_part_data(data, start, end)


async def multipart(request, file_field, text_fields=()):
    if request.headers.get("content-type", "").split(";")[0].lower() != "multipart/form-data":
        raise HTTPException(415, "Expected multipart form")
    try:
        form = await PDFMultipartParser(request.headers, request.stream(), max_files=1,
                                        max_fields=len(text_fields) + 1).parse()
    except OversizedPDF:
        raise HTTPException(413, "PDF exceeds size limit")
    except MultiPartException:
        raise HTTPException(422, "Invalid multipart fields")
    try:
        fields = [key for key, _ in form.multi_items()]
        if sorted(fields) != sorted([file_field, *text_fields]):
            raise HTTPException(422, "Invalid multipart fields")
        upload = form[file_field]
        if not isinstance(upload, UploadFile):
            raise HTTPException(422, "Expected file")
        data = bytearray()
        while chunk := await upload.read(65536):
            data.extend(chunk)
            if len(data) > LIMIT:
                raise HTTPException(413, "PDF exceeds size limit")
        if not re.match(rb"%PDF-[12]\.\d(?:\r|\n)", data) or not data.rstrip().endswith(b"%%EOF"):
            raise HTTPException(415, "Invalid PDF")
        filename = (upload.filename or "document.pdf").replace("\\", "/").split("/")[-1]
        filename = "".join(c for c in filename if c.isprintable() and c not in '"')
        filename = filename.strip(" .")[:255] or "document.pdf"
        return filename, bytes(data), {field: form[field] for field in text_fields}
    finally:
        await form.close()


class PrivateFiles:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)

    def clean_unreferenced(self, active_identifiers):
        cutoff = time.time() - 24 * 60 * 60
        active = set(active_identifiers)
        for path in self.directory.iterdir():
            try:
                identifier = UUID(path.name)
            except ValueError:
                continue
            if str(identifier) == path.name and identifier not in active and path.is_file():
                if path.stat().st_mtime < cutoff:
                    path.unlink(missing_ok=True)

    def save(self, content):
        identifier = uuid4()
        path = self.directory / str(identifier)
        with path.open("xb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        with _directory_fd(self.directory) as fd:
            os.fsync(fd)
        return identifier

    def available(self, identifier):
        return (self.directory / str(identifier)).is_file()

    def download(self, metadata):
        return FileResponse(self.directory / metadata["identifier"], media_type="application/pdf",
                            filename=metadata["filename"], headers={
                                "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})



@contextmanager
def _directory_fd(directory):
    fd = os.open(directory, os.O_RDONLY)
    try:
        yield fd
    finally:
        os.close(fd)
