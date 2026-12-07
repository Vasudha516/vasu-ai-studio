from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.utils.decorators import method_decorator

from config.ratelimit import rate_limit_html

from .forms import ProfileForm, SignupForm


@method_decorator(rate_limit_html("login", limit=10, window=300), name="dispatch")
class VasuLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


@rate_limit_html("signup", limit=8, window=3600)
def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Welcome to VASU AI STUDIO!")
        return redirect("home")
    return render(request, "accounts/signup.html", {"form": form})


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile updated.")
        return redirect("profile")
    return render(request, "accounts/profile.html", {"form": form})
