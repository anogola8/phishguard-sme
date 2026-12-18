from django.utils.text import slugify
from rest_framework import serializers
from .models import (
    EmailTemplate, TemplateApproval, TemplateCategory, TemplateVariable, TemplateVersion,
)
from . import services


class TemplateCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TemplateCategory
        fields = ("id", "slug", "name", "description", "difficulty", "learning_objective")
        read_only_fields = fields


class TemplateVariableSerializer(serializers.ModelSerializer):
    class Meta:
        model = TemplateVariable
        fields = ("id", "key", "label", "description")
        read_only_fields = fields


class TemplateVersionSerializer(serializers.ModelSerializer):
    edited_by_email = serializers.EmailField(source="edited_by.email", read_only=True)

    class Meta:
        model = TemplateVersion
        fields = (
            "id", "version_number", "subject", "sender_display_name", "body",
            "difficulty", "learning_objective", "expected_warning_signs",
            "edited_by_email", "created_at",
        )
        read_only_fields = fields


class TemplateApprovalSerializer(serializers.ModelSerializer):
    decided_by_email = serializers.EmailField(source="decided_by.email", read_only=True)

    class Meta:
        model = TemplateApproval
        fields = ("id", "version_number", "decision", "notes",
                  "decided_by_email", "created_at")
        read_only_fields = fields


class EmailTemplateSerializer(serializers.ModelSerializer):
    category = TemplateCategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=TemplateCategory.objects.all(), source="category", write_only=True
    )
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)

    class Meta:
        model = EmailTemplate
        fields = (
            "id", "name", "slug", "category", "category_id",
            "subject", "sender_display_name", "body",
            "difficulty", "learning_objective", "expected_warning_signs",
            "audience_note", "status", "current_version",
            "created_by_email", "created_at", "updated_at", "archived_at",
        )
        read_only_fields = (
            "id", "slug", "status", "current_version",
            "created_at", "updated_at", "archived_at",
        )

    def validate_body(self, value):
        unknown = services.validate_variables(value)
        if unknown:
            raise serializers.ValidationError(
                f"Unknown template variables: {', '.join(unknown)}."
            )
        return value

    def create(self, validated_data):
        org = self.context["request"].organization
        actor = self.context["request"].user
        name = validated_data.get("name", "")
        base_slug = slugify(name)[:180] or "template"
        slug = base_slug
        i = 2
        while EmailTemplate.objects.filter(organization=org, slug=slug).exists():
            slug = f"{base_slug}-{i}"
            i += 1
        validated_data["slug"] = slug
        return services.create_template(
            organization=org, actor=actor, data=validated_data
        )

    def update(self, instance, validated_data):
        actor = self.context["request"].user
        return services.update_template(
            template=instance, actor=actor, data=validated_data
        )


class TemplatePreviewSerializer(serializers.Serializer):
    context = serializers.DictField(
        child=serializers.CharField(allow_blank=True), required=False, default=dict
    )

    def to_representation(self, instance):
        template = instance
        ctx = self.validated_data.get("context", {})
        defaults = {
            "first_name": "Alex",
            "organization_name": template.organization.name,
            "department": "Finance",
            "campaign_ref": "PREVIEW",
            "tracking_token": "[TRACKING_TOKEN]",
        }
        defaults.update(ctx)
        return services.render_template(template, defaults)
