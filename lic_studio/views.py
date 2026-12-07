from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .constants import CATEGORIES, DEFAULT_DISCLAIMER, LENGTHS
from .models import LicProject


@login_required
def lic_list(request):
    if request.method == "POST":
        title = (request.POST.get("title") or "").strip()[:140] or "Untitled LIC video"
        valid_cat = {c for c, _ in CATEGORIES}
        valid_len = {n for n, _ in LENGTHS}
        category = request.POST.get("category") if request.POST.get("category") in valid_cat else "awareness"
        try:
            length = int(request.POST.get("duration_seconds"))
        except (TypeError, ValueError):
            length = 60
        project = LicProject.objects.create(
            user=request.user, title=title, category=category, duration_seconds=length if length in valid_len else 60,
            language=request.POST.get("language") if request.POST.get("language") in ("te", "en") else "te",
            aspect=request.POST.get("aspect") if request.POST.get("aspect") in ("9:16", "16:9", "1:1") else "9:16",
            agent_name=request.user.first_name, phone=getattr(getattr(request.user, "profile", None), "phone", ""),
            disclaimer=DEFAULT_DISCLAIMER,
        )
        return redirect(project)
    return render(request, "lic/list.html", {
        "projects": LicProject.objects.filter(user=request.user), "categories": CATEGORIES, "lengths": LENGTHS,
    })


@login_required
def lic_project(request, pk):
    project = get_object_or_404(LicProject, pk=pk, user=request.user)
    return render(request, "lic/project.html", {
        "project": project, "categories": CATEGORIES, "lengths": LENGTHS,
        "transitions": LicProject.TRANSITIONS, "genders": LicProject.GENDERS,
    })


@login_required
@require_POST
def lic_delete(request, pk):
    project = get_object_or_404(LicProject, pk=pk, user=request.user)
    project.delete()
    messages.success(request, "Project deleted.")
    return redirect("lic_list")
