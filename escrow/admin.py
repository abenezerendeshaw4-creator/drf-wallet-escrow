from django.contrib import admin

from escrow.models import Escrow


@admin.register(Escrow)
class EscrowAdmin(admin.ModelAdmin):
    list_display = ("id", "buyer", "seller", "amount", "currency", "status", "created_at")
    list_filter = ("status", "currency")
    # Status changes must go through the service layer so the ledger stays consistent.
    readonly_fields = [f.name for f in Escrow._meta.fields]
