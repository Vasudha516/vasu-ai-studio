from django.contrib import admin

from .models import LicProject, LicScene


class SceneInline(admin.TabularInline):
    model = LicScene
    extra = 0
    fields = ("order", "narration", "needs_review", "clip_status", "audio_status")
    readonly_fields = ("clip_status", "audio_status")


@admin.register(LicProject)
class LicProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "category", "language", "aspect", "merge_status", "updated_at")
    list_filter = ("category", "language", "merge_status")
    search_fields = ("title", "user__username")
    inlines = [SceneInline]
