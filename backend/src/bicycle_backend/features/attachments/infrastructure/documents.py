from uuid import UUID
from fastapi import HTTPException


class PostgresSetupDocuments:
    def __init__(self, gateway, files):
        self.gateway = gateway
        self.files = files

    def download(self, actor, identifier):
        metadata = self.gateway.call("read_setup_document", UUID(actor["identifier"]) if actor else None,
                                     identifier)
        if metadata is None:
            raise HTTPException(404, "Document not found")
        return self.files.download(metadata)

    def replace(self, actor, identifier, filename, content):
        document = self.files.save(content)
        return self.gateway.call("replace_setup_document", UUID(actor["identifier"]), identifier,
                                 document, filename, len(content))


class PostgresResultsDocuments:
    def __init__(self, gateway, files):
        self.gateway = gateway
        self.files = files

    def download(self, actor, identifier):
        metadata = self.gateway.call("read_results_document", UUID(actor["identifier"]) if actor else None,
                                     identifier)
        if metadata is None:
            raise HTTPException(404, "Document not found")
        return self.files.download(metadata)

    def replace(self, actor, identifier, filename, content):
        document = self.files.save(content)
        return self.gateway.call("replace_results_document", UUID(actor["identifier"]), identifier,
                                 document, filename, len(content))
