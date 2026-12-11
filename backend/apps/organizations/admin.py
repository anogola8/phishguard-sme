from django.contrib import admin
from .models import Organization, OrganizationSettings, Department, Employee, Membership


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "industry", "size", "contact_email", "created_at")
    search_fields = ("name", "industry", "contact_email")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(OrganizationSettings)
class OrganizationSettingsAdmin(admin.ModelAdmin):
    list_display = ("organization", "max_emails_per_campaign", "updated_at")


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "organization", "created_at")
    list_filter = ("organization",)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("email", "organization", "department", "is_active")
    list_filter = ("organization", "department", "is_active")
    search_fields = ("email", "first_name", "last_name")


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "organization", "role", "is_active")
    list_filter = ("organization", "role", "is_active")
