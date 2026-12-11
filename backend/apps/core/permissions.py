from rest_framework.permissions import BasePermission


def user_has_org_role(user, organization, *allowed_roles):
    if user is None or not user.is_authenticated or organization is None:
        return False
    from apps.organizations.models import Membership
    return Membership.objects.filter(
        user=user, organization=organization, is_active=True, role__in=allowed_roles
    ).exists()


class HasOrgRole(BasePermission):
    """
    Requires the request user to have one of `required_roles` within
    `request.organization`. The view is responsible for setting
    `request.organization` in `initial()` BEFORE this permission runs.
    """

    required_roles = ()

    def has_permission(self, request, view):
        org = getattr(request, "organization", None)
        if org is None:
            return False
        roles = getattr(view, "required_roles", self.required_roles)
        if not roles:
            return user_has_org_role(
                request.user, org, "owner", "security_admin",
                "awareness_manager", "department_manager", "employee",
            )
        return user_has_org_role(request.user, org, *roles)


class IsOrganizationMember(HasOrgRole):
    required_roles = (
        "owner", "security_admin", "awareness_manager",
        "department_manager", "employee",
    )
