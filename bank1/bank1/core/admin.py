from django.contrib import admin
from .models import (
    Account,
    CustomerProfile,
    Transfer,
    Transaction,
    LedgerEntry,
    DailyTransferLimit,
    AuditLog,
)   
admin.site.register(Account)
admin.site.register(CustomerProfile)
admin.site.register(Transfer)
admin.site.register(Transaction)
admin.site.register(LedgerEntry)
admin.site.register(DailyTransferLimit)
admin.site.register(AuditLog)


