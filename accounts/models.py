from django.conf import settings
from django.db import models


class Profile(models.Model):
    LANGUAGES = [("en", "English"), ("te", "Telugu")]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    phone = models.CharField(max_length=20, blank=True)
    business_name = models.CharField(max_length=120, blank=True)
    preferred_language = models.CharField(max_length=2, choices=LANGUAGES, default="en")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Profile of {self.user}"
