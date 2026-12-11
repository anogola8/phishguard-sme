import threading

_local = threading.local()


def get_current_organization():
    return getattr(_local, "organization", None)


def get_current_user():
    return getattr(_local, "user", None)


class TenantMiddleware:
    """
    Attaches the active organization to a thread-local so scoped managers can
    filter automatically. Simple Phase 1 resolution: if the user has exactly
    one active membership, use it.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _local.organization = None
        _local.user = getattr(request, "user", None)

        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            from apps.organizations.models import Membership
            membership = (
                Membership.objects
                .filter(user=user, is_active=True)
                .select_related("organization")
                .first()
            )
            if membership:
                _local.organization = membership.organization

        response = self.get_response(request)
        _local.organization = None
        _local.user = None
        return response
