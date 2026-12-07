from django.urls import path

from . import api

urlpatterns = [
    path("<int:pk>/state/", api.state, name="lic_api_state"),
    path("<int:pk>/save/", api.save, name="lic_api_save"),
    path("<int:pk>/upload/", api.upload, name="lic_api_upload"),
    path("<int:pk>/script/", api.script, name="lic_api_script"),
    path("<int:pk>/scenes/", api.scenes, name="lic_api_scenes"),
    path("<int:pk>/scene/<int:sid>/clip/", api.scene_clip, name="lic_api_scene_clip"),
    path("<int:pk>/scene/<int:sid>/audio/", api.scene_audio, name="lic_api_scene_audio"),
    path("<int:pk>/generate-all/", api.generate_all, name="lic_api_generate_all"),
    path("<int:pk>/merge/", api.merge, name="lic_api_merge"),
]
