from django.contrib import admin

from wallets.models import LedgerEntry, Wallet


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ("id", "owner", "currency", "balance", "created_at")
    list_filter = ("currency",)
    readonly_fields = ("balance",)  # balances change only through the ledger services


@admin.register(LedgerEntry)
class LedgerEntryAdmin(admin.ModelAdmin):
    list_display = ("id", "wallet", "kind", "amount", "balance_after", "reference", "created_at")
    list_filter = ("kind",)

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False
