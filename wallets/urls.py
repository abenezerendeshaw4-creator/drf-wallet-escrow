from django.urls import path

from wallets.views import (
    DepositView,
    LedgerEntryListView,
    TransferView,
    WalletDetailView,
    WalletListCreateView,
)

urlpatterns = [
    path("", WalletListCreateView.as_view(), name="wallet-list"),
    path("transfers/", TransferView.as_view(), name="transfer"),
    path("<int:pk>/", WalletDetailView.as_view(), name="wallet-detail"),
    path("<int:pk>/entries/", LedgerEntryListView.as_view(), name="wallet-entries"),
    path("<int:pk>/deposit/", DepositView.as_view(), name="wallet-deposit"),
]
