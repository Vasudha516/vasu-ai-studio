from django.contrib import admin

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "business_name", "phone", "preferred_language", "created_at")
    search_fields = ("user__username", "user__email", "business_name")
