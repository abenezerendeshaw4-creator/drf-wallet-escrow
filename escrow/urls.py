from django.urls import path

from escrow.views import (
    DisputeView,
    EscrowDetailView,
    EscrowListCreateView,
    RefundView,
    ReleaseView,
    ResolveView,
)

urlpatterns = [
    path("", EscrowListCreateView.as_view(), name="escrow-list"),
    path("<int:pk>/", EscrowDetailView.as_view(), name="escrow-detail"),
    path("<int:pk>/release/", ReleaseView.as_view(), name="escrow-release"),
    path("<int:pk>/refund/", RefundView.as_view(), name="escrow-refund"),
    path("<int:pk>/dispute/", DisputeView.as_view(), name="escrow-dispute"),
    path("<int:pk>/resolve/", ResolveView.as_view(), name="escrow-resolve"),
]
