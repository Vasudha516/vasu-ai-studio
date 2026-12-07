from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import Profile

User = get_user_model()


class SignupForm(UserCreationForm):
    email = forms.EmailField(required=True)
    accept_terms = forms.BooleanField(
        label="I will only upload photos I own or have permission to use, and I accept the Terms.",
        error_messages={"required": "You must accept to continue."},
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = "4 to 30 characters. Letters, numbers and @ . + - _ only. No spaces."
        self.fields["username"].widget.attrs.update({"maxlength": "30", "minlength": "4", "autocomplete": "username"})

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if len(username) < 4:
            raise forms.ValidationError("Username must be at least 4 characters.")
        if len(username) > 30:
            raise forms.ValidationError("Username must be 30 characters or fewer.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
        return user


class ProfileForm(forms.Form):
    first_name = forms.CharField(max_length=60, required=False, label="Display name")
    phone = forms.CharField(max_length=20, required=False)
    business_name = forms.CharField(max_length=120, required=False)
    preferred_language = forms.ChoiceField(choices=Profile.LANGUAGES)

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        profile, _ = Profile.objects.get_or_create(user=user)
        self.profile = profile
        initial = {
            "first_name": user.first_name,
            "phone": profile.phone,
            "business_name": profile.business_name,
            "preferred_language": profile.preferred_language,
        }
        super().__init__(*args, initial=initial, **kwargs)

    def save(self):
        d = self.cleaned_data
        self.user.first_name = d["first_name"]
        self.user.save(update_fields=["first_name"])
        self.profile.phone = d["phone"]
        self.profile.business_name = d["business_name"]
        self.profile.preferred_language = d["preferred_language"]
        self.profile.save()
