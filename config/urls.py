from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path

admin.site.site_header = "VASU AI STUDIO Admin"
admin.site.site_title = "VASU AI STUDIO"
admin.site.index_title = "Administration"


def healthz(request):
    return HttpResponse("ok", content_type="text/plain")


urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz", healthz),
    path("accounts/", include("accounts.urls")),
    path("api/lic/", include("lic_studio.api_urls")),
    path("api/", include("studio.api_urls")),
    path("lic/", include("lic_studio.urls")),
    path("", include("studio.urls")),
]
