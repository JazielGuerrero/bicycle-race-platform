from uuid import UUID
from psycopg.types.json import Jsonb


class PostgresEditions:
    def __init__(self, gateway, files):
        self.gateway = gateway
        self.files = files

    def create(self, actor, name, filename, content):
        document = self.files.save(content)
        return self.gateway.call("create_edition", UUID(actor["identifier"]), name,
                                 document, filename, len(content))

    def list(self, actor, owned):
        return self.gateway.call("list_editions", UUID(actor["identifier"]) if actor else None, owned)

    def read(self, actor, identifier):
        return self.gateway.call("read_edition", UUID(actor["identifier"]) if actor else None, identifier)

    def patch(self, actor, identifier, changes):
        actor_id = UUID(actor["identifier"])
        with self.gateway.transaction() as call:
            edition = call("patch_edition", actor_id, identifier, Jsonb(changes))
            if changes.get("status") == "completed":
                document = call("completion_document_identifier", actor_id, identifier)
                if not self.files.available(document):
                    raise RuntimeError("Ready results document unavailable")
            return edition
