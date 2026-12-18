from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/orgs/", include("apps.organizations.urls")),
    path("api/orgs/", include("apps.templates_engine.urls")),
    path("api/orgs/", include("apps.campaigns.urls")),
    path("sim/", include("apps.simulation.urls")),
]
