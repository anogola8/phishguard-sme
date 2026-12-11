from django.db import models
from .middleware import get_current_organization


class TenantScopedManager(models.Manager):
    """
    Manager that filters every query to the current thread-local organization
    (if set).
    """

    def get_queryset(self):
        qs = super().get_queryset()
        org = get_current_organization()
        if org is not None:
            return qs.filter(organization=org)
        return qs
