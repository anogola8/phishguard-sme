import pytest
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model

from apps.organizations.models import Membership, Organization, OrganizationSettings


@pytest.fixture
def org_a(db, owner):
    org = Organization.objects.create(name="Org A", slug="org-a")
    OrganizationSettings.objects.create(organization=org)
    Membership.objects.create(user=owner, organization=org, role="owner")
    return org


@pytest.fixture
def org_b(db):
    User = get_user_model()
    other = User.objects.create_user(email="other@test.local", password="OtherPassw0rd!")
    org = Organization.objects.create(name="Org B", slug="org-b")
    OrganizationSettings.objects.create(organization=org)
    Membership.objects.create(user=other, organization=org, role="owner")
    return org


def test_departments_cross_tenant_403(owner_client, org_a, org_b):
    r = owner_client.get(f"/api/orgs/{org_b.slug}/departments/")
    assert r.status_code == 403


def test_templates_cross_tenant_403(owner_client, org_a, org_b):
    r = owner_client.get(f"/api/orgs/{org_b.slug}/templates/")
    assert r.status_code == 403


def test_campaigns_cross_tenant_403(owner_client, org_a, org_b):
    r = owner_client.get(f"/api/orgs/{org_b.slug}/campaigns/")
    assert r.status_code == 403


def test_unauthenticated_gets_403_or_401(db):
    """Anonymous request must be rejected before any org-scoped action runs.

    `db` fixture is required because DRF's viewset initial() resolves the
    organization from the URL slug before permission evaluation; this hits
    the database even for anonymous users.
    """
    c = APIClient()
    r = c.get("/api/orgs/org-a/departments/")
    assert r.status_code in (401, 403)
