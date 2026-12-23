from uuid import UUID

from psycopg.types.json import Jsonb


class PostgresResults:
    def __init__(self, gateway):
        self.gateway = gateway

    def save(self, actor, race, entry, payload):
        return self.gateway.call("save_result", UUID(actor["identifier"]), race, entry, Jsonb(payload))

    def read(self, actor, race, entry):
        return self.gateway.call("read_result", UUID(actor["identifier"]) if actor else None, race, entry)

    def collection(self, actor, race):
        return self.gateway.call("read_results", UUID(actor["identifier"]) if actor else None, race)
