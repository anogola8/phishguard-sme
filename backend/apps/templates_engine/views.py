from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.permissions import IsOrganizationMember
from apps.organizations.models import Organization
from .models import EmailTemplate, TemplateApproval, TemplateCategory, TemplateVariable
from .serializers import (
    EmailTemplateSerializer, TemplateApprovalSerializer,
    TemplateCategorySerializer, TemplatePreviewSerializer,
    TemplateVariableSerializer, TemplateVersionSerializer,
)


class TemplateCatalogViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        kind = self.kwargs.get("kind")
        if kind == "categories":
            return TemplateCategory.objects.all()
        return TemplateVariable.objects.all()

    def get_serializer_class(self):
        if self.kwargs.get("kind") == "categories":
            return TemplateCategorySerializer
        return TemplateVariableSerializer


class EmailTemplateViewSet(viewsets.ModelViewSet):
    serializer_class = EmailTemplateSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember]

    def initial(self, request, *args, **kwargs):
        org_slug = kwargs.get("org_slug")
        if org_slug and getattr(request, "user", None) and request.user.is_authenticated:
            request.organization = get_object_or_404(Organization, slug=org_slug)
        super().initial(request, *args, **kwargs)

    def get_queryset(self):
        return EmailTemplate.objects.filter(
            organization=self.request.organization
        ).select_related("category", "created_by")

    @action(detail=True, methods=["get"], url_path="preview")
    def preview(self, request, org_slug=None, pk=None):
        template = self.get_object()
        ctx = {k: v for k, v in request.query_params.items()}
        serializer = TemplatePreviewSerializer(instance=template, data={"context": ctx})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="versions")
    def versions(self, request, org_slug=None, pk=None):
        template = self.get_object()
        return Response(TemplateVersionSerializer(template.versions.all(), many=True).data)

    @action(detail=True, methods=["get"], url_path="approvals")
    def approvals(self, request, org_slug=None, pk=None):
        template = self.get_object()
        return Response(
            TemplateApprovalSerializer(template.approvals.all(), many=True).data
        )

    @action(detail=True, methods=["post"], url_path="decide")
    def decide(self, request, org_slug=None, pk=None):
        template = self.get_object()
        decision = request.data.get("decision")
        if decision not in TemplateApproval.Decision.values:
            return Response(
                {"detail": f"decision must be one of {TemplateApproval.Decision.values}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        from .services import decide_template
        template = decide_template(
            template=template, actor=request.user,
            decision=decision, notes=request.data.get("notes", ""),
        )
        return Response(EmailTemplateSerializer(template, context={"request": request}).data)
