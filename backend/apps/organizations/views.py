from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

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
        return Response(OrganizationSerializer(orgs, many=True, context={"request": request}).data)

    def post(self, request):
        serializer = OrganizationRegisterSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        org = serializer.save()
        return Response(
            OrganizationSerializer(org, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class DepartmentViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    permission_classes = [IsAuthenticated, IsOrganizationMember]

    def _get_org(self):
        org = get_object_or_404(Organization, slug=self.kwargs["org_slug"])
        self.request.organization = org
        return org

    def get_queryset(self):
        org = self._get_org()
        return Department.objects.filter(organization=org)

    def perform_create(self, serializer):
        org = self._get_org()
        serializer.save(organization=org)
