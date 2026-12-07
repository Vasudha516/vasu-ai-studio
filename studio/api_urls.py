from django.urls import path

from . import api

urlpatterns = [
    path("upload-image/", api.upload_image, name="api_upload_image"),
    path("upload-audio/", api.upload_audio, name="api_upload_audio"),
    path("analyze-image/", api.analyze_image, name="api_analyze_image"),
    path("jobs/photo-video/", api.job_photo_video, name="api_job_photo_video"),
    path("jobs/text-video/", api.job_text_video, name="api_job_text_video"),
    path("jobs/image/", api.job_image, name="api_job_image"),
    path("jobs/tts/", api.job_tts, name="api_job_tts"),
    path("jobs/avatar/", api.job_avatar, name="api_job_avatar"),
    path("jobs/script/", api.job_script, name="api_job_script"),
    path("jobs/editor-export/", api.job_editor_export, name="api_job_editor_export"),
    path("jobs/<int:pk>/", api.JobDetailView.as_view(), name="api_job_detail"),
    path("assets/", api.AssetListView.as_view(), name="api_assets"),
    path("assets/<int:pk>/delete/", api.asset_delete, name="api_asset_delete"),
]
