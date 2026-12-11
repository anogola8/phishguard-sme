from django.urls import path, re_path
from .views import OrganizationListCreateView, DepartmentViewSet

department_list = DepartmentViewSet.as_view({
    "get": "list",
    "post": "create",
})
department_detail = DepartmentViewSet.as_view({
    "get": "retrieve",
    "put": "update",
    "patch": "partial_update",
    "delete": "destroy",
})

urlpatterns = [
    path("", OrganizationListCreateView.as_view(), name="org-list-create"),
    re_path(r"^(?P<org_slug>[-\w]+)/departments/$", department_list, name="department-list"),
    re_path(r"^(?P<org_slug>[-\w]+)/departments/(?P<pk>\d+)/$", department_detail, name="department-detail"),
]
