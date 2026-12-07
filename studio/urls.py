from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("studio/photo-to-video/", views.photo_to_video, name="photo_to_video"),
    path("studio/text-to-video/", views.text_to_video, name="text_to_video"),
    path("studio/trending/", views.trending, name="trending"),
    path("studio/image-generator/", views.image_generator, name="image_generator"),
    path("studio/talking-photo/", views.avatar, name="avatar"),
    path("studio/script-writer/", views.script_writer, name="script_writer"),
    path("studio/voice-studio/", views.voice_studio, name="voice_studio"),
    path("studio/editor/", views.editor, name="editor"),
    path("studio/my-creations/", views.creations, name="creations"),
    path("studio/templates/", views.templates_page, name="templates_page"),
    path("studio/settings/", views.settings_page, name="settings_page"),
    path("manage/", views.manage_overview, name="manage_overview"),
    path("files/<int:pk>/", views.asset_file, name="asset_file"),
    path("files/<int:pk>/script.txt", views.asset_text, name="asset_text"),
]
