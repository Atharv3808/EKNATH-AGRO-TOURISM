from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import RoleCode


class HasAllowedRole(BasePermission):
    """
    Base role permission. Subclasses or views define `allowed_roles` or
    `read_roles` / `write_roles`.
    """

    allowed_roles: tuple[str, ...] = ()

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if user.is_superuser:
            return True

        view_roles = getattr(view, "allowed_roles", None)
        if view_roles is not None:
            return user.has_role(*view_roles)

        if self.allowed_roles:
            return user.has_role(*self.allowed_roles)
        return False


class IsSuperAdmin(HasAllowedRole):
    allowed_roles = (RoleCode.SUPER_ADMIN,)


class IsAdminOrAbove(HasAllowedRole):
    allowed_roles = (RoleCode.SUPER_ADMIN, RoleCode.ADMIN)


class IsManagerOrAbove(HasAllowedRole):
    allowed_roles = (RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.MANAGER)


class IsAccountantOrAbove(HasAllowedRole):
    allowed_roles = (
        RoleCode.SUPER_ADMIN,
        RoleCode.ADMIN,
        RoleCode.MANAGER,
        RoleCode.ACCOUNTANT,
    )


class IsStaffOrAbove(HasAllowedRole):
    allowed_roles = (
        RoleCode.SUPER_ADMIN,
        RoleCode.ADMIN,
        RoleCode.MANAGER,
        RoleCode.ACCOUNTANT,
        RoleCode.STAFF,
    )


class ReadAllStaffWriteManagerOrAbove(BasePermission):
    """All authenticated active roles can read; Manager/Admin/SuperAdmin can write."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if user.is_superuser:
            return True
        if request.method in SAFE_METHODS:
            return user.has_role(
                RoleCode.SUPER_ADMIN,
                RoleCode.ADMIN,
                RoleCode.MANAGER,
                RoleCode.ACCOUNTANT,
                RoleCode.STAFF,
            )
        return user.has_role(RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.MANAGER)


class ReadAllStaffWriteAdminOrAbove(BasePermission):
    """All authenticated active roles can read; Admin/SuperAdmin can write."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if user.is_superuser:
            return True
        if request.method in SAFE_METHODS:
            return user.has_role(
                RoleCode.SUPER_ADMIN,
                RoleCode.ADMIN,
                RoleCode.MANAGER,
                RoleCode.ACCOUNTANT,
                RoleCode.STAFF,
            )
        return user.has_role(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)
