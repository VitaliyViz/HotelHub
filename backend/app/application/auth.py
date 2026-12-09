class InvalidCredentials(Exception):
    pass


class AuthenticationService:
    def __init__(self, users, hash_password, verify_password, create_access_token):
        self.users = users
        self.hash_password = hash_password
        self.verify_password = verify_password
        self.create_access_token = create_access_token

    def register(self, name: str, email: str, password: str):
        return self.users.create_customer(name, email.strip().lower(), self.hash_password(password))

    def login(self, email: str, password: str) -> str:
        user = self.users.by_email(email.strip().lower())
        if user is None or not self.verify_password(password, user.password_hash):
            raise InvalidCredentials
        return self.create_access_token(user.id)
