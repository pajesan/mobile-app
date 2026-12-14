from django.contrib import messages
from django.contrib.auth import views as auth
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.views.decorators.http import require_http_methods
from rest_framework.exceptions import APIException

from . import models, serializers, services
from .account_forms import ManagedAccountForm, NewAccountForm
from .reports import filter_requests, summarize


class DeskAuthenticationForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.maintenance_admin:
            raise self.get_invalid_login_error()


def admin_required(view):
    @login_required
    def wrapped(request, *args, **kwargs):
        if not request.user.maintenance_admin:
            raise PermissionDenied()
        return view(request, *args, **kwargs)
    return wrapped


@admin_required
def dashboard(request, page="Dashboard"):
    items = models.ServiceRequest.objects.select_related("category", "room__building", "technician")
    try:
        items = filter_requests(items, request.GET)
    except APIException as exc:
        messages.error(request, str(exc.detail))
    report = summarize(items)
    status_counts = [(label, report["status"][value]) for value, label in models.ServiceRequest.Status.choices]
    filters = request.GET.copy()
    filters.pop("page", None)
    return render(request, "dashboard.html", {
        "title": page, "report": report, "status_counts": status_counts, "items": Paginator(items, 25).get_page(request.GET.get("page")),
        "status_options": models.ServiceRequest.Status.choices, "priority_options": models.ServiceRequest.Priority.choices,
        "filters": filters.urlencode(),
    })


@admin_required
@require_http_methods(["GET", "POST"])
def detail(request, pk):
    item = get_object_or_404(models.ServiceRequest, pk=pk)
    if request.method == "POST":
        payload = serializers.Action(data=request.POST)
        try:
            payload.is_valid(raise_exception=True)
            services.change(request.user, item.pk, **payload.validated_data)
        except APIException as exc:
            messages.error(request, str(exc.detail))
        else:
            messages.success(request, "Request updated.")
        return redirect("desk-detail", pk=pk)
    return render(request, "detail.html", {
        "item": item, "actions": services.allowed_actions(request.user, item),
        "technicians": models.User.objects.filter(role=models.User.Role.TECHNICIAN, is_active=True).order_by("username"),
        "priorities": models.ServiceRequest.Priority.choices,
    })



def managed_accounts():
    return models.User.objects.filter(
        role__in=[models.User.Role.REQUESTER, models.User.Role.TECHNICIAN],
        is_staff=False, is_superuser=False,
    )


@admin_required
def accounts(request):
    items = managed_accounts().filter(username__icontains=request.GET.get("q", "")[:150])
    items = items.annotate(active_jobs=Count("jobs", filter=Q(jobs__status__in=["assigned", "in_progress"])))
    return render(request, "accounts.html", {
        "accounts": Paginator(items.order_by("username"), 25).get_page(request.GET.get("page")),
    })


@admin_required
@require_http_methods(["GET", "POST"])
def account_form(request, pk=None):
    data = request.POST if request.method == "POST" else None
    if pk is None:
        form = NewAccountForm(data)
        title = "Create account"
    else:
        account = get_object_or_404(managed_accounts(), pk=pk)
        form = ManagedAccountForm(data, instance=account)
        title = f"Edit {account.username}"
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Account saved.")
        return redirect("desk-accounts")
    return render(request, "account_form.html", {"form": form, "title": title})

urlpatterns = [
    path("accounts/", accounts, name="desk-accounts"),
    path("accounts/new/", account_form, name="desk-account-new"),
    path("accounts/<int:pk>/", account_form, name="desk-account-edit"),
    path("", dashboard, name="dashboard"),
    path("requests/", dashboard, {"page": "Maintenance requests"}, name="desk-requests"),
    path("reports/", dashboard, {"page": "Reports and analytics"}, name="desk-reports"),
    path("requests/<int:pk>/", detail, name="desk-detail"),
    path(
        "login/",
        auth.LoginView.as_view(
            template_name="login.html",
            authentication_form=DeskAuthenticationForm,
            extra_context={"mobile_app_download_url": settings.MOBILE_APP_DOWNLOAD_URL},
        ),
    ),
    path("logout/", auth.LogoutView.as_view(), name="desk-logout"),
]
