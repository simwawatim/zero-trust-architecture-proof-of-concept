import uuid
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class CustomerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    phone_number = models.CharField(max_length=20)
    national_id = models.CharField(max_length=30, unique=True)
    address = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.user.username


class Account(models.Model):

    ACCOUNT_TYPES = (
        ("SAVINGS", "Savings"),
        ("CURRENT", "Current"),
    )

    ACCOUNT_STATUS = (
        ("ACTIVE", "Active"),
        ("FROZEN", "Frozen"),
        ("CLOSED", "Closed"),
    )

    customer = models.ForeignKey(CustomerProfile, on_delete=models.CASCADE)
    account_number = models.CharField(max_length=20, unique=True)
    account_type = models.CharField(max_length=20, choices=ACCOUNT_TYPES)
    balance = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    status = models.CharField(max_length=10, choices=ACCOUNT_STATUS, default="ACTIVE")
    daily_limit = models.DecimalField(max_digits=15, decimal_places=2, default=5000)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.account_number


class Card(models.Model):

    CARD_STATUS = (
        ("ACTIVE", "Active"),
        ("BLOCKED", "Blocked"),
        ("EXPIRED", "Expired"),
    )

    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    card_number = models.CharField(max_length=16, unique=True)
    expiry_date = models.DateField()
    status = models.CharField(max_length=10, choices=CARD_STATUS, default="ACTIVE")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.card_number


class Transfer(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    sender_account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="sent_transfers")
    receiver_account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="received_transfers")
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    status = models.CharField(max_length=20, default="PENDING")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return str(self.reference)


class Transaction(models.Model):

    TRANSACTION_TYPES = (
        ("DEBIT", "Debit"),
        ("CREDIT", "Credit"),
    )

    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    transfer = models.ForeignKey(Transfer, null=True, blank=True, on_delete=models.SET_NULL)
    transaction_type = models.CharField(max_length=10, choices=TRANSACTION_TYPES)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    balance_after = models.DecimalField(max_digits=15, decimal_places=2)
    description = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.transaction_type} - {self.amount}"


class LedgerEntry(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, editable=False)
    debit_account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="ledger_debits")
    credit_account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="ledger_credits")
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return str(self.reference)


class IdempotencyKey(models.Model):
    key = models.CharField(max_length=255, unique=True)
    request_hash = models.TextField()
    response_data = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)


class DailyTransferLimit(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    date = models.DateField(default=timezone.now)
    total_transferred = models.DecimalField(max_digits=15, decimal_places=2, default=0)

    class Meta:
        unique_together = ("account", "date")


class AuditLog(models.Model):
    user = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=255)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    metadata = models.JSONField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.action