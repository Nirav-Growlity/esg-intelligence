from typing import Any, ClassVar

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower

from core.db import uuidv7_pk
from tenancy.kinds import Kind
from tenancy.managers import identity_filter


class ClientRole(models.TextChoices):
    """The closed list of client roles, checked on the server (security finding S7)."""

    ORG_ADMIN = "org_admin", "Org Admin"
    OWNER = "owner", "Owner"
    MANAGER = "manager", "Manager"
    USER = "user", "User"


class PlatformRole(models.TextChoices):
    SUPER_ADMIN = "super_admin", "Super Admin"
    ADMIN = "admin", "Admin"
    ADMIN_USER = "admin_user", "Admin User"


class AccountStatus(models.TextChoices):
    # Created, has not set a password yet (ADR 0010).
    INVITED = "invited"
    ACTIVE = "active"


class UserManager(BaseUserManager["User"]):
    def get_queryset(self) -> models.QuerySet[User]:
        queryset = super().get_queryset()
        condition = identity_filter()
        return queryset if condition is None else queryset.filter(condition)

    def get_by_natural_key(self, username: str | None) -> User:
        return self.get(email__iexact=username)


class User(AbstractBaseUser):
    """A person who signs in: client user, platform staff, or both (one org per user, as today)."""

    tenancy: ClassVar[Kind] = "identity"

    id = uuidv7_pk()
    email = models.EmailField(max_length=254)
    name = models.CharField(max_length=50, blank=True)
    mobile = models.CharField(max_length=20, blank=True)
    designation = models.CharField(max_length=50, blank=True)
    org = models.ForeignKey(
        "orgs.Organization", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    role = models.CharField(max_length=20, choices=ClientRole.choices, blank=True)
    platform_role = models.CharField(max_length=20, choices=PlatformRole.choices, blank=True)
    # Stored grants for Admin and Admin User; Super Admin's are computed (permissions.md).
    staff_permissions = models.JSONField(default=list, blank=True)
    staff_permissions_updated_by = models.UUIDField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=AccountStatus.choices, default=AccountStatus.INVITED
    )
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    objects: ClassVar[UserManager] = UserManager()

    class Meta:
        db_table = "accounts_user"
        constraints = [
            models.UniqueConstraint(Lower("email"), name="user_email_unique_ci"),
            # Target of the site assignment's same-org foreign key (sites/migrations/0002).
            models.UniqueConstraint(fields=["org", "id"], name="user_org_id_unique"),
        ]

    def __str__(self) -> str:
        return self.email

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)


class PlatformRoleSetting(models.Model):
    """A platform role can be switched off; its holders then have no staff context."""

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    key = models.CharField(max_length=20, choices=PlatformRole.choices, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "accounts_platform_role"

    def __str__(self) -> str:
        return self.key


class OneTimeLinkPurpose(models.TextChoices):
    INVITE = "invite"
    RESET = "reset"


class OneTimeLink(models.Model):
    """Invite and reset links. Only a hash is stored; using or replacing a link deletes it."""

    tenancy: ClassVar[Kind] = "identity"

    id = uuidv7_pk()
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    purpose = models.CharField(max_length=10, choices=OneTimeLinkPurpose.choices)
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "accounts_one_time_link"

    def __str__(self) -> str:
        return f"{self.purpose} link"
