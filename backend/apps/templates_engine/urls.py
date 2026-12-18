from django.urls import re_path
from .views import EmailTemplateViewSet, TemplateCatalogViewSet

catalog_list = TemplateCatalogViewSet.as_view({"get": "list"})
template_list = EmailTemplateViewSet.as_view({"get": "list", "post": "create"})
template_detail = EmailTemplateViewSet.as_view({
    "get": "retrieve", "put": "update", "patch": "partial_update", "delete": "destroy",
})
template_preview = EmailTemplateViewSet.as_view({"get": "preview"})
template_versions = EmailTemplateViewSet.as_view({"get": "versions"})
template_approvals = EmailTemplateViewSet.as_view({"get": "approvals"})
template_decide = EmailTemplateViewSet.as_view({"post": "decide"})

urlpatterns = [
    re_path(r"^catalog/(?P<kind>categories|variables)/$", catalog_list, name="template-catalog"),
    re_path(r"^(?P<org_slug>[-\w]+)/templates/$", template_list, name="template-list"),
    re_path(r"^(?P<org_slug>[-\w]+)/templates/(?P<pk>\d+)/$", template_detail, name="template-detail"),
    re_path(r"^(?P<org_slug>[-\w]+)/templates/(?P<pk>\d+)/preview/$", template_preview, name="template-preview"),
    re_path(r"^(?P<org_slug>[-\w]+)/templates/(?P<pk>\d+)/versions/$", template_versions, name="template-versions"),
    re_path(r"^(?P<org_slug>[-\w]+)/templates/(?P<pk>\d+)/approvals/$", template_approvals, name="template-approvals"),
    re_path(r"^(?P<org_slug>[-\w]+)/templates/(?P<pk>\d+)/decide/$", template_decide, name="template-decide"),
]
