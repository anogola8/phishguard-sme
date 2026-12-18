from django.contrib import admin
from .models import (
    Campaign, CampaignApproval, CampaignStatusHistory, CampaignTarget,
)


class CampaignTargetInline(admin.TabularInline):
    model = CampaignTarget
    extra = 0


class CampaignStatusHistoryInline(admin.TabularInline):
    model = CampaignStatusHistory
    extra = 0
    readonly_fields = ("from_status", "to_status", "changed_by", "notes", "created_at")
    can_delete = False


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display = ("name", "organization", "status", "scheduled_start", "scheduled_end", "created_by")
    list_filter = ("organization", "status", "template__category")
    search_fields = ("name",)
    inlines = [CampaignTargetInline, CampaignStatusHistoryInline]


@admin.register(CampaignApproval)
class CampaignApprovalAdmin(admin.ModelAdmin):
    list_display = ("campaign", "decision", "decided_by", "created_at")
    list_filter = ("decision",)
