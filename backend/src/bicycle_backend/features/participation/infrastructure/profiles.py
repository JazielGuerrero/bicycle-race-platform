from uuid import UUID


class PostgresProfiles:
    def __init__(self, gateway):
        self.gateway = gateway

    def create(self, actor, kind, name):
        return self.gateway.call("create_profile", UUID(actor["identifier"]), kind, name)

    def list(self, actor, kind):
        return self.gateway.call("list_profiles", UUID(actor["identifier"]), kind)

    def read(self, actor, kind, identifier):
        return self.gateway.call("read_profile", UUID(actor["identifier"]), kind, identifier)

    def rename(self, actor, kind, identifier, name):
        return self.gateway.call("rename_profile", UUID(actor["identifier"]), kind, identifier, name)

    def associate(self, actor, team_identifier, rider_identifier):
        return self.gateway.call("associate_roster_member", UUID(actor["identifier"]),
                                 team_identifier, rider_identifier)

    def roster(self, actor, team_identifier):
        return self.gateway.call("list_roster_members", UUID(actor["identifier"]), team_identifier)

    def owned_entries(self, actor):
        return self.gateway.call("list_owned_entries", UUID(actor["identifier"]))

    def edition_entries(self, actor, identifier):
        return self.gateway.call("read_draft_entries", UUID(actor["identifier"]), identifier)

    def reject_draft_registration(self, actor, identifier):
        return self.gateway.call("reject_draft_registration", UUID(actor["identifier"]), identifier)
