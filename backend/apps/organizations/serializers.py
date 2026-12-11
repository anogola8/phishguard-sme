from django.utils.text import slugify
from rest_framework import serializers
from .models import Organization, Department, Employee, Membership, OrganizationSettings


class OrganizationSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = ("id", "name", "slug", "industry", "size", "description",
                  "contact_email", "contact_phone", "created_at", "role")
        read_only_fields = ("id", "slug", "created_at", "role")

    def get_role(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        m = obj.memberships.filter(user=request.user, is_active=True).first()
        return m.role if m else None


class OrganizationRegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    industry = serializers.CharField(required=False, allow_blank=True, max_length=120)
    size = serializers.CharField(required=False, allow_blank=True, max_length=40)
    description = serializers.CharField(required=False, allow_blank=True)
    contact_email = serializers.EmailField(required=False, allow_blank=True)

    def validate_name(self, value):
        if Organization.objects.filter(name__iexact=value).exists():
            raise serializers.ValidationError("Organization name already exists.")
        return value

    def create(self, validated_data):
        user = self.context["request"].user
        base_slug = slugify(validated_data["name"])[:180] or "org"
        slug = base_slug
        i = 2
        while Organization.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{i}"
            i += 1
        org = Organization.objects.create(slug=slug, **validated_data)
        OrganizationSettings.objects.create(organization=org)
        Membership.objects.create(user=user, organization=org, role="owner")
        return org


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ("id", "name", "description", "created_at")
        read_only_fields = ("id", "created_at")


class EmployeeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Employee
        fields = ("id", "email", "first_name", "last_name", "job_role",
                  "department", "is_active", "created_at")
        read_only_fields = ("id", "created_at")
