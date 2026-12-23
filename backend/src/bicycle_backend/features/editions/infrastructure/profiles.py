from uuid import UUID


class PostgresProfiles:
    def __init__(self, gateway):
        self.gateway = gateway

    def create(self, actor, kind, name):
        return self.gateway.call("create_profile", UUID(actor["identifier"]), kind, name)

    def list(self, actor, kind):
        return self.gateway.call("list_profiles", UUID(actor["identifier"]), kind)
