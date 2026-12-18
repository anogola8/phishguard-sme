from django.urls import re_path
from .views import CampaignViewSet

campaign_list = CampaignViewSet.as_view({"get": "list", "post": "create"})
campaign_detail = CampaignViewSet.as_view({
    "get": "retrieve", "put": "update", "patch": "partial_update", "delete": "destroy",
})
campaign_submit = CampaignViewSet.as_view({"post": "submit"})
campaign_decide = CampaignViewSet.as_view({"post": "decide"})
campaign_schedule = CampaignViewSet.as_view({"post": "schedule"})
campaign_launch = CampaignViewSet.as_view({"post": "launch"})
campaign_cancel = CampaignViewSet.as_view({"post": "cancel"})
campaign_targets = CampaignViewSet.as_view({"get": "targets"})
campaign_history = CampaignViewSet.as_view({"get": "history"})
campaign_approvals = CampaignViewSet.as_view({"get": "approvals"})
campaign_events = CampaignViewSet.as_view({"get": "events"})

urlpatterns = [
    re_path(r"^(?P<org_slug>[-\w]+)/campaigns/$", campaign_list, name="campaign-list"),
    re_path(r"^(?P<org_slug>[-\w]+)/campaigns/(?P<pk>\d+)/$", campaign_detail, name="campaign-detail"),
    re_path(r"^(?P<org_slug>[-\w]+)/campaigns/(?P<pk>\d+)/submit/$", campaign_submit, name="campaign-submit"),
    re_path(r"^(?P<org_slug>[-\w]+)/campaigns/(?P<pk>\d+)/decide/$", campaign_decide, name="campaign-decide"),
    re_path(r"^(?P<org_slug>[-\w]+)/campaigns/(?P<pk>\d+)/schedule/$", campaign_schedule, name="campaign-schedule"),
    re_path(r"^(?P<org_slug>[-\w]+)/campaigns/(?P<pk>\d+)/launch/$", campaign_launch, name="campaign-launch"),
    re_path(r"^(?P<org_slug>[-\w]+)/campaigns/(?P<pk>\d+)/cancel/$", campaign_cancel, name="campaign-cancel"),
    re_path(r"^(?P<org_slug>[-\w]+)/campaigns/(?P<pk>\d+)/targets/$", campaign_targets, name="campaign-targets"),
    re_path(r"^(?P<org_slug>[-\w]+)/campaigns/(?P<pk>\d+)/history/$", campaign_history, name="campaign-history"),
    re_path(r"^(?P<org_slug>[-\w]+)/campaigns/(?P<pk>\d+)/approvals/$", campaign_approvals, name="campaign-approvals"),
    re_path(r"^(?P<org_slug>[-\w]+)/campaigns/(?P<pk>\d+)/events/$", campaign_events, name="campaign-events"),
]
