import os

from django.contrib import admin, messages
from django.db.models import Sum

from . import runner
from .models import Announcement, Asset, GenerationJob, ProviderSetting, TrendingCategory, VideoTemplate


@admin.register(TrendingCategory)
class TrendingCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "order", "is_active")
    list_editable = ("order", "is_active")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(VideoTemplate)
class VideoTemplateAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "default_aspect", "is_featured", "is_active", "updated_at")
    list_filter = ("category", "is_featured", "is_active")
    list_editable = ("is_featured", "is_active")
    search_fields = ("title", "prompt")


@admin.register(ProviderSetting)
class ProviderSettingAdmin(admin.ModelAdmin):
    list_display = ("kind", "provider", "enabled", "requires_payment", "key_status", "updated_at")
    list_filter = ("kind", "enabled")
    fields = ("kind", "provider", "enabled", "requires_payment", "notes")

    @admin.display(description="API key in environment?")
    def key_status(self, obj):
        env = {"anthropic": "ANTHROPIC_API_KEY", "replicate": "REPLICATE_API_TOKEN", "azure": "AZURE_SPEECH_KEY"}.get(obj.provider.lower())
        if not env:
            return "-"
        return "Yes" if os.environ.get(env) else "NO"


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "is_active", "created_at")
    list_editable = ("is_active",)


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "kind", "title", "is_demo", "size_kb", "created_at")
    list_filter = ("kind", "is_demo")
    search_fields = ("title", "user__username")
    readonly_fields = ("user", "kind", "file", "size", "created_at", "consent_confirmed")

    @admin.display(description="Size (KB)")
    def size_kb(self, obj):
        return round(obj.size / 1024)

    def changelist_view(self, request, extra_context=None):
        total = Asset.objects.aggregate(t=Sum("size"))["t"] or 0
        extra_context = {**(extra_context or {}), "title": f"Assets - total stored: {total / 1048576:.1f} MB"}
        return super().changelist_view(request, extra_context)


@admin.action(description="Retry selected failed jobs")
def retry_jobs(modeladmin, request, queryset):
    count = 0
    for job in queryset.filter(status=GenerationJob.FAILED):
        job.status, job.progress, job.error, job.message = GenerationJob.QUEUED, 0, "", "Retrying…"
        job.save()
        runner.enqueue(job.pk)
        count += 1
    messages.info(request, f"Re-queued {count} job(s).")


@admin.action(description="Mark selected queued/running jobs as failed")
def mark_failed(modeladmin, request, queryset):
    n = queryset.filter(status__in=[GenerationJob.QUEUED, GenerationJob.RUNNING]).update(
        status=GenerationJob.FAILED, message="Stopped by an administrator."
    )
    messages.info(request, f"Marked {n} job(s) as failed.")


@admin.register(GenerationJob)
class GenerationJobAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "kind", "status", "progress", "is_demo", "provider", "created_at")
    list_filter = ("status", "kind", "is_demo")
    search_fields = ("user__username", "message")
    readonly_fields = ("user", "kind", "params", "result_asset", "created_at", "updated_at")
    actions = [retry_jobs, mark_failed]
