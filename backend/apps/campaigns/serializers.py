from rest_framework import serializers

from apps.organizations.models import Department, Employee
from apps.templates_engine.models import EmailTemplate
from apps.templates_engine.serializers import EmailTemplateSerializer

from .models import (
    Campaign, CampaignApproval, CampaignStatusHistory, CampaignTarget,
)


class CampaignTargetSerializer(serializers.ModelSerializer):
    employee_email = serializers.EmailField(source="employee.email", read_only=True)

    class Meta:
        model = CampaignTarget
        fields = ("id", "employee", "employee_email", "added_at")
        read_only_fields = ("id", "employee_email", "added_at")


class CampaignStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_email = serializers.EmailField(source="changed_by.email", read_only=True)

    class Meta:
        model = CampaignStatusHistory
        fields = ("id", "from_status", "to_status", "changed_by_email", "notes", "created_at")
        read_only_fields = fields


class CampaignApprovalSerializer(serializers.ModelSerializer):
    decided_by_email = serializers.EmailField(source="decided_by.email", read_only=True)

    class Meta:
        model = CampaignApproval
        fields = ("id", "decision", "decided_by_email", "notes", "created_at")
        read_only_fields = fields


class CampaignSerializer(serializers.ModelSerializer):
    template = EmailTemplateSerializer(read_only=True)
    template_id = serializers.PrimaryKeyRelatedField(
        queryset=EmailTemplate.objects.all(), source="template", write_only=True
    )
    target_departments = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Department.objects.all(), required=False
    )
    target_employee_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Employee.objects.all(), required=False, write_only=True
    )
    target_count = serializers.SerializerMethodField()
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)
    approved_by_email = serializers.EmailField(source="approved_by.email", read_only=True)

    class Meta:
        model = Campaign
        fields = (
            "id", "name", "objectives", "status",
            "template", "template_id",
            "scheduled_start", "scheduled_end", "difficulty",
            "target_departments", "target_employee_ids", "target_count",
            "created_by_email", "approved_by_email", "approved_at",
            "launched_at", "cancelled_at", "cancel_reason",
            "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "status", "approved_by_email", "approved_at",
            "launched_at", "cancelled_at", "cancel_reason",
            "created_at", "updated_at", "target_count",
        )

    def get_target_count(self, obj):
        return obj.targets.count()

    def validate(self, attrs):
        request = self.context["request"]
        org = request.organization
        template = attrs.get("template")
        if template and template.organization_id != org.id:
            raise serializers.ValidationError(
                {"template_id": "Template does not belong to this organization."}
            )
        departments = attrs.get("target_departments")
        if departments:
            for d in departments:
                if d.organization_id != org.id:
                    raise serializers.ValidationError(
                        {"target_departments": f"Department {d.name} does not belong to this organization."}
                    )
        employees = attrs.get("target_employee_ids")
        if employees:
            for e in employees:
                if e.organization_id != org.id:
                    raise serializers.ValidationError(
                        {"target_employee_ids": f"Employee {e.email} does not belong to this organization."}
                    )
                if not e.is_active:
                    raise serializers.ValidationError(
                        {"target_employee_ids": f"Employee {e.email} is inactive."}
                    )
        start = attrs.get("scheduled_start")
        end = attrs.get("scheduled_end")
        if start and end and start >= end:
            raise serializers.ValidationError(
                {"scheduled_end": "scheduled_end must be after scheduled_start."}
            )
        return attrs

    def create(self, validated_data):
        from . import services
        request = self.context["request"]
        departments = validated_data.pop("target_departments", None)
        employees = validated_data.pop("target_employee_ids", None)
        return services.create_campaign(
            organization=request.organization,
            actor=request.user,
            data=validated_data,
            department_ids=[d.id for d in departments] if departments is not None else None,
            employee_ids=[e.id for e in employees] if employees is not None else None,
        )

    def update(self, instance, validated_data):
        from . import services
        request = self.context["request"]
        departments = validated_data.pop("target_departments", None)
        employees = validated_data.pop("target_employee_ids", None)
        return services.update_campaign(
            campaign=instance,
            actor=request.user,
            data=validated_data,
            department_ids=[d.id for d in departments] if departments is not None else None,
            employee_ids=[e.id for e in employees] if employees is not None else None,
        )


class CampaignDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=CampaignApproval.Decision.choices)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class CampaignScheduleSerializer(serializers.Serializer):
    scheduled_start = serializers.DateTimeField()
    scheduled_end = serializers.DateTimeField()

    def validate(self, attrs):
        if attrs["scheduled_start"] >= attrs["scheduled_end"]:
            raise serializers.ValidationError("scheduled_start must be before scheduled_end.")
        return attrs


class CampaignCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")
