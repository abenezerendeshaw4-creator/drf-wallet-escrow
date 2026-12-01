from django.contrib import admin
from django.urls import include, path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/token/", TokenObtainPairView.as_view(), name="token"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("api/accounts/", include("accounts.urls")),
    path("api/wallets/", include("wallets.urls")),
    path("api/escrows/", include("escrow.urls")),
    path("api/audit/", include("audit.urls")),
]
