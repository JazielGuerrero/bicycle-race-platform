from pwdlib import PasswordHash


class PostgresAccounts:
    def __init__(self, gateway):
        self.transaction = gateway.transaction
        self.passwords = PasswordHash.recommended()
        self.dummy_hash = self.passwords.hash("dummy-password")
