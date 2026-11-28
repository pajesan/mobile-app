from campus.admin import site
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from campus import api

router = DefaultRouter()
router.register("buildings", api.Buildings)
router.register("rooms", api.Rooms)
router.register("categories", api.Categories)
router.register("requests", api.Requests)
router.register("notifications", api.Notifications)

urlpatterns = [
    path("", include("campus.web")),
    path("admin/", site.urls),
    path("api/", include(router.urls)),
    path("api/auth/register/", api.Register.as_view()),
    path("api/auth/login/", api.Login.as_view()),
    path("api/auth/logout/", api.Logout.as_view()),
    path("api/profile/", api.Profile.as_view()),
    path("api/attachments/<int:pk>/file/", api.AttachmentFile.as_view(), name="attachment-file"),
    path("api/reports/", api.Reports.as_view()),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
]
