from typing import Any

from allauth.account.auth_backends import AuthenticationBackend

from accounts.models import User


class Backend(AuthenticationBackend):
    """allauth's backend; signing in still refuses inactive accounts.

    Loading the session's user does not: accounts.principal decides, because login as may act
    for an inactive client, and an ordinary inactive user must get "user_deleted", not look
    signed out.
    """

    def get_user(self, user_id: Any) -> User | None:
        return User.objects.filter(pk=user_id).first()
