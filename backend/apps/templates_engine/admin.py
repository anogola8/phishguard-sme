from django.contrib import admin
from .models import (
    EmailTemplate, TemplateApproval, TemplateCategory, TemplateVariable, TemplateVersion,
)


@admin.register(TemplateCategory)
class TemplateCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "difficulty")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(TemplateVariable)
class TemplateVariableAdmin(admin.ModelAdmin):
    list_display = ("key", "label")


@admin.register(EmailTemplate)
class EmailTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "organization", "category", "status", "current_version", "updated_at")
    list_filter = ("organization", "category", "status")
    search_fields = ("name", "subject")


@admin.register(TemplateVersion)
class TemplateVersionAdmin(admin.ModelAdmin):
    list_display = ("template", "version_number", "created_at")
    list_filter = ("template__organization",)


@admin.register(TemplateApproval)
class TemplateApprovalAdmin(admin.ModelAdmin):
    list_display = ("template", "version_number", "decision", "decided_by", "created_at")
    list_filter = ("decision",)
