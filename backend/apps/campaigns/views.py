from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.permissions import IsOrganizationMember
from apps.organizations.models import Organization
from apps.simulation import services as sim_services
from .models import Campaign
from .serializers import (
    CampaignApprovalSerializer, CampaignCancelSerializer, CampaignDecisionSerializer,
    CampaignScheduleSerializer, CampaignSerializer, CampaignStatusHistorySerializer,
    CampaignTargetSerializer,
)
from . import services


class CampaignViewSet(viewsets.ModelViewSet):
    serializer_class = CampaignSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember]

    def initial(self, request, *args, **kwargs):
        org_slug = kwargs.get("org_slug")
        if org_slug and getattr(request, "user", None) and request.user.is_authenticated:
            request.organization = get_object_or_404(Organization, slug=org_slug)
        super().initial(request, *args, **kwargs)

    def get_queryset(self):
        return (
            Campaign.objects.filter(organization=self.request.organization)
            .select_related("template", "created_by", "approved_by")
            .prefetch_related("target_departments", "targets")
        )

    @action(detail=True, methods=["post"], url_path="submit")
    def submit(self, request, org_slug=None, pk=None):
        campaign = self.get_object()
        try:
            services.submit_for_review(campaign=campaign, actor=request.user)
        except ValidationError as exc:
            return Response({"detail": str(exc.detail)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CampaignSerializer(campaign, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="decide")
    def decide(self, request, org_slug=None, pk=None):
        campaign = self.get_object()
        ser = CampaignDecisionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            services.decide(
                campaign=campaign, actor=request.user,
                decision=ser.validated_data["decision"],
                notes=ser.validated_data.get("notes", ""),
            )
        except ValidationError as exc:
            return Response({"detail": str(exc.detail)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CampaignSerializer(campaign, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="schedule")
    def schedule(self, request, org_slug=None, pk=None):
        campaign = self.get_object()
        ser = CampaignScheduleSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            services.schedule(
                campaign=campaign, actor=request.user,
                start=ser.validated_data["scheduled_start"],
                end=ser.validated_data["scheduled_end"],
            )
        except ValidationError as exc:
            return Response({"detail": str(exc.detail)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CampaignSerializer(campaign, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="launch")
    def launch(self, request, org_slug=None, pk=None):
        campaign = self.get_object()
        try:
            sim_services.launch_campaign(
                campaign=campaign, actor=request.user, request=request,
            )
        except ValidationError as exc:
            return Response({"detail": str(exc.detail)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CampaignSerializer(campaign, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, org_slug=None, pk=None):
        campaign = self.get_object()
        ser = CampaignCancelSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        reason = ser.validated_data.get("reason", "")
        try:
            # kill switch: if running or scheduled, invalidate tokens + cancel
            if campaign.status in (Campaign.Status.RUNNING, Campaign.Status.SCHEDULED):
                sim_services.cancel_running_campaign(
                    campaign=campaign, actor=request.user, reason=reason,
                )
            else:
                services.cancel(campaign=campaign, actor=request.user, reason=reason)
        except ValidationError as exc:
            return Response({"detail": str(exc.detail)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CampaignSerializer(campaign, context={"request": request}).data)

    @action(detail=True, methods=["get"], url_path="targets")
    def targets(self, request, org_slug=None, pk=None):
        campaign = self.get_object()
        return Response(CampaignTargetSerializer(campaign.targets.all(), many=True).data)

    @action(detail=True, methods=["get"], url_path="history")
    def history(self, request, org_slug=None, pk=None):
        campaign = self.get_object()
        return Response(
            CampaignStatusHistorySerializer(campaign.status_history.all(), many=True).data
        )

    @action(detail=True, methods=["get"], url_path="approvals")
    def approvals(self, request, org_slug=None, pk=None):
        campaign = self.get_object()
        return Response(
            CampaignApprovalSerializer(campaign.approvals.all(), many=True).data
        )

    @action(detail=True, methods=["get"], url_path="events")
    def events(self, request, org_slug=None, pk=None):
        """List interaction events for a campaign. Phase 3 minimal."""
        from apps.simulation.models import InteractionEvent
        campaign = self.get_object()
        qs = InteractionEvent.objects.filter(token__campaign=campaign).select_related(
            "token", "token__employee"
        ).order_by("-created_at")[:500]
        data = [
            {
                "id": e.id,
                "type": e.type,
                "employee_email": e.token.employee.email,
                "created_at": e.created_at.isoformat(),
                "metadata": e.metadata,
            }
            for e in qs
        ]
        return Response({"count": len(data), "events": data})
