from django.urls import path

from accounts.views import KycUpdateView, MeView, RegisterView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("me/", MeView.as_view(), name="me"),
    path("<int:user_id>/kyc/", KycUpdateView.as_view(), name="kyc-update"),
]
