class PostgresSetupDocuments:
    def __init__(self, gateway, files):
        self.transaction = gateway.transaction
        self.files = files


class PostgresResultsDocuments:
    def __init__(self, gateway, files):
        self.transaction = gateway.transaction
        self.files = files
