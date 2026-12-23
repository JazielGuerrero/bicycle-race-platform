from pwdlib import PasswordHash


class PostgresAccounts:
    def __init__(self, gateway):
        self.gateway = gateway
        self.passwords = PasswordHash.recommended()
        self.dummy_hash = self.passwords.hash("dummy-password")

    def register(self, details):
        return self.gateway.call("register_user", details.name, details.email,
                                 self.passwords.hash(details.password), details.role)

    def sign_in(self, details, address):
        with self.gateway.transaction() as call:
            state = call("begin_sign_in", details.email, address)
            if state["throttled"]:
                return 429, None
            verified = self.passwords.verify(details.password, state["password_hash"] or self.dummy_hash)
            if not verified or state["user"] is None:
                call("fail_sign_in", details.email, address)
                return 401, None
            return 201, state["user"]
