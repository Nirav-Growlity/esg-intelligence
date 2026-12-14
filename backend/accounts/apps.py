from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "accounts"

    def ready(self) -> None:
        from allauth.account.signals import password_reset
        from django.contrib.auth.signals import user_logged_out, user_login_failed

        from accounts import signals

        user_login_failed.connect(signals.login_failed, dispatch_uid="accounts.login_failed")
        user_logged_out.connect(signals.logged_out, dispatch_uid="accounts.logged_out")
        password_reset.connect(signals.password_reset, dispatch_uid="accounts.password_reset")
