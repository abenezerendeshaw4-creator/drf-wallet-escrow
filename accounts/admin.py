from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import User


@admin.register(User)
class PlatformUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "kyc_status", "is_active")
    list_filter = ("role", "kyc_status", "is_active")
    fieldsets = UserAdmin.fieldsets + (("Platform", {"fields": ("role", "kyc_status")}),)
