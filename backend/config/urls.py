import os
from pathlib import Path

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import FileResponse, Http404
from django.urls import include, path, re_path
from django.views.static import serve
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.core.views import HealthCheckView
from .runtime_paths import get_frontend_dist_dir


def serve_spa(request, path_suffix: str = ""):
    dist_dir = get_frontend_dist_dir()
    if not dist_dir:
        raise Http404("Frontend build not found.")
    candidate = (dist_dir / path_suffix).resolve() if path_suffix else (dist_dir / "index.html")
    if path_suffix and candidate.is_file() and str(candidate).startswith(str(dist_dir.resolve())):
        return FileResponse(open(candidate, "rb"))
    index_file = dist_dir / "index.html"
    if not index_file.is_file():
        raise Http404("Frontend index.html not found.")
    return FileResponse(open(index_file, "rb"), content_type="text/html")


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", HealthCheckView.as_view(), name="api-health-alias"),
    path("api/v1/", include("apps.core.urls")),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.customers.urls")),
    path("api/v1/", include("apps.vendors.urls")),
    path("api/v1/", include("apps.bookings.urls")),
    path("api/v1/", include("apps.catalog.urls")),
    path("api/v1/", include("apps.gst.urls")),
    path("api/v1/", include("apps.billing.urls")),
    path("api/v1/", include("apps.payments.urls")),
    path("api/v1/", include("apps.expenses.urls")),
    path("api/v1/", include("apps.reports.urls")),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif os.environ.get("SERVE_LOCAL_MEDIA", "false").lower() in ("true", "1", "yes"):
    urlpatterns += [
        re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    ]

if os.environ.get("SERVE_FRONTEND_SPA", "false").lower() in ("true", "1", "yes"):
    urlpatterns += [
        re_path(r"^(?!api/|admin/|media/|static/).*$", serve_spa),
    ]
