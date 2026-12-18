import pytest
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model

from apps.organizations.models import Membership, Organization, OrganizationSettings
from apps.templates_engine.models import TemplateCategory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def owner(db):
    User = get_user_model()
    return User.objects.create_user(email="owner@test.local", password="OwnerPassw0rd!")


@pytest.fixture
def outsider(db):
    User = get_user_model()
    return User.objects.create_user(email="outsider@test.local", password="OutsiderPassw0rd!")


@pytest.fixture
def org(db, owner):
    org = Organization.objects.create(name="Test Org", slug="test-org")
    OrganizationSettings.objects.create(organization=org)
    Membership.objects.create(user=owner, organization=org, role="owner")
    return org


@pytest.fixture
def owner_client(api_client, owner, org):
    api_client.force_login(owner)
    return api_client


@pytest.fixture
def outsider_client(api_client, outsider):
    api_client.force_login(outsider)
    return api_client


@pytest.fixture
def category(db):
    return TemplateCategory.objects.create(
        slug="suspicious_link",
        name="Suspicious link",
        difficulty=2,
        learning_objective="Recognize deceptive links",
    )
