from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditLog
from apps.audit.services import log as audit_log
from apps.core.permissions import IsOrganizationMember
from .models import Organization, Department
from .serializers import (
    DepartmentSerializer,
    OrganizationRegisterSerializer,
    OrganizationSerializer,
)


class OrganizationListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        orgs = Organization.objects.filter(
            memberships__user=request.user, memberships__is_active=True
        ).distinct()
        return Response(
            OrganizationSerializer(orgs, many=True, context={"request": request}).data
        )

    def post(self, request):
        serializer = OrganizationRegisterSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        org = serializer.save()
        audit_log(
            organization=org, actor=request.user,
            action=AuditLog.Action.ORG_REGISTERED,
            object_type="organization", object_id=org.id,
            metadata={"name": org.name},
        )
        return Response(
            OrganizationSerializer(org, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class DepartmentViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember]

    def initial(self, request, *args, **kwargs):
        org_slug = kwargs.get("org_slug")
        if org_slug and getattr(request, "user", None) and request.user.is_authenticated:
            request.organization = get_object_or_404(Organization, slug=org_slug)
        super().initial(request, *args, **kwargs)

    def get_queryset(self):
        return Department.objects.filter(organization=self.request.organization)

    def perform_create(self, serializer):
        dept = serializer.save(organization=self.request.organization)
        audit_log(
            organization=self.request.organization,
            actor=self.request.user,
            action=AuditLog.Action.DEPT_CREATED,
            object_type="department", object_id=dept.id,
            metadata={"name": dept.name},
        )

    def perform_update(self, serializer):
        dept = serializer.save()
        audit_log(
            organization=self.request.organization,
            actor=self.request.user,
            action=AuditLog.Action.DEPT_UPDATED,
            object_type="department", object_id=dept.id,
            metadata={"name": dept.name},
        )

    def perform_destroy(self, instance):
        dept_id = instance.id
        name = instance.name
        instance.delete()
        audit_log(
            organization=self.request.organization,
            actor=self.request.user,
            action=AuditLog.Action.DEPT_DELETED,
            object_type="department", object_id=dept_id,
            metadata={"name": name},
        )
