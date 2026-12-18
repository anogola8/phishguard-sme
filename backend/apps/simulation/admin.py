from django.contrib import admin
from .models import (
    CampaignMetricsSnapshot, DeliveryEvent, InteractionEvent, SimulationToken,
)


@admin.register(SimulationToken)
class SimulationTokenAdmin(admin.ModelAdmin):
    list_display = ("id", "campaign", "employee", "expires_at", "consumed_at", "created_at")
    list_filter = ("campaign",)
    readonly_fields = ("token_hash", "created_at")


@admin.register(DeliveryEvent)
class DeliveryEventAdmin(admin.ModelAdmin):
    list_display = ("token", "status", "backend", "attempt", "created_at")
    list_filter = ("status", "backend")


@admin.register(InteractionEvent)
class InteractionEventAdmin(admin.ModelAdmin):
    list_display = ("token", "type", "created_at")
    list_filter = ("type",)


@admin.register(CampaignMetricsSnapshot)
class CampaignMetricsSnapshotAdmin(admin.ModelAdmin):
    list_display = ("campaign", "recipients", "deliveries_delivered",
                    "unique_link_clicks", "unique_reports", "updated_at")
