import pytest
from django.contrib.auth import get_user_model

from apps.audit.models import AuditLog
from apps.organizations.models import Membership, Organization, OrganizationSettings


@pytest.fixture
def org_with_owner(db, owner):
    org = Organization.objects.create(name="Audit Org", slug="audit-org")
    OrganizationSettings.objects.create(organization=org)
    Membership.objects.create(user=owner, organization=org, role="owner")
    return org


def test_audit_log_on_department_create(owner_client, org_with_owner):
    r = owner_client.post(
        f"/api/orgs/{org_with_owner.slug}/departments/",
        {"name": "Ops", "description": "x"},
        format="json",
    )
    assert r.status_code == 201
    assert AuditLog.objects.filter(organization=org_with_owner).count() >= 1
