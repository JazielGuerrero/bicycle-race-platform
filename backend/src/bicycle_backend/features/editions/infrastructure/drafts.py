class PostgresEditions:
    def __init__(self, gateway, files):
        self.transaction = gateway.transaction
        self.files = files
