from django.urls import path
from .views import (
    CreateAccountView,
    AccountDetailView,
    LoginView,
    ProfileSettingsView,
    TransferHistoryView,
    TransferView,
    TransactionHistoryView,
)

urlpatterns = [
    path("create-account/", CreateAccountView.as_view()),
    path("account/", AccountDetailView.as_view()),
    path("transfer/", TransferView.as_view()),
    path("transactions/", TransactionHistoryView.as_view()),
    path("login/", LoginView.as_view()),
    path('transactions/', TransactionHistoryView.as_view(), name='transactions'),
    path('transfers/', TransferHistoryView.as_view(), name='transfer-history'),
    path('profile/', ProfileSettingsView.as_view(), name='profile-settings'),
]