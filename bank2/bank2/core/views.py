import uuid
from decimal import Decimal
from django.db import transaction
from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import (
    Account,
    CustomerProfile,
    Transfer,
    Transaction,
    LedgerEntry,
    DailyTransferLimit,
    AuditLog,
)
from django.contrib.auth import authenticate
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

import uuid
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from .models import Account, CustomerProfile, AuditLog
from django.db.models import Q


class CreateAccountView(APIView):
    permission_classes = [] 

    def post(self, request):

        username = request.data.get("username")
        password = request.data.get("password")
        phone = request.data.get("phone_number")
        national_id = request.data.get("national_id")
        address = request.data.get("address")
        account_type = request.data.get("account_type")
        
        if not all([username, password, phone, national_id, address, account_type]):
            return Response({"error": "All fields are required"}, status=400)

        if account_type not in ["SAVINGS", "CURRENT"]:
            return Response({"error": "Invalid account type"}, status=400)

        if User.objects.filter(username=username).exists():
            return Response({"error": "Username already exists"}, status=400)

        if CustomerProfile.objects.filter(national_id=national_id).exists():
            return Response({"error": "National ID already registered"}, status=400)

        try:
            with transaction.atomic():
                user = User.objects.create(
                    username=username,
                    password=make_password(password),
                )

                profile = CustomerProfile.objects.create(
                    user=user,
                    phone_number=phone,
                    national_id=national_id,
                    address=address,
                )
                account_number = str(uuid.uuid4().int)[:10]

                account = Account.objects.create(
                    customer=profile,
                    account_number=account_number,
                    account_type=account_type,
                    balance=0,
                )

                AuditLog.objects.create(
                    user=user,
                    action="ACCOUNT_CREATED",
                    ip_address=request.META.get("REMOTE_ADDR"),
                    metadata={
                        "account_number": account_number,
                        "account_type": account_type
                    }
                )

            return Response({
                "message": "User and account created successfully",
                "username": user.username,
                "account_number": account.account_number
            }, status=201)

        except Exception as e:
            return Response({"error": str(e)}, status=500)
class AccountDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):

        try:
            profile = CustomerProfile.objects.get(user=request.user)
            account = Account.objects.get(customer=profile)
        except Account.DoesNotExist:
            return Response({"error": "Account not found"}, status=404)

        return Response({
            "account_number": account.account_number,
            "balance": account.balance,
            "status": account.status,
            "type": account.account_type
        })
        

class TransferView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):

        to_account_number = request.data.get("to_account")
        amount = request.data.get("amount")

        if not to_account_number or not amount:
            return Response({"error": "Missing fields"}, status=400)

        try:
            amount = Decimal(amount)
            if amount <= 0:
                return Response({"error": "Invalid amount"}, status=400)
        except:
            return Response({"error": "Invalid amount format"}, status=400)

        try:
            profile = CustomerProfile.objects.get(user=request.user)
            sender = Account.objects.select_for_update().get(customer=profile)
            receiver = Account.objects.select_for_update().get(account_number=to_account_number)
        except Account.DoesNotExist:
            return Response({"error": "Account not found"}, status=404)

        if sender.status != "ACTIVE":
            return Response({"error": "Account not active"}, status=400)

        # Check balance
        if sender.balance < amount:
            return Response({"error": "Insufficient funds"}, status=400)

        # Check daily limit
        today = timezone.now().date()
        daily, created = DailyTransferLimit.objects.get_or_create(
            account=sender,
            date=today,
        )

        if daily.total_transferred + amount > sender.daily_limit:
            return Response({"error": "Daily transfer limit exceeded"}, status=400)

        with transaction.atomic():

            sender.balance -= amount
            receiver.balance += amount

            sender.save()
            receiver.save()

            transfer = Transfer.objects.create(
                sender_account=sender,
                receiver_account=receiver,
                amount=amount,
                status="COMPLETED"
            )

            # Double-entry ledger
            LedgerEntry.objects.create(
                debit_account=sender,
                credit_account=receiver,
                amount=amount
            )

            Transaction.objects.create(
                account=sender,
                transfer=transfer,
                transaction_type="DEBIT",
                amount=amount,
                balance_after=sender.balance,
                description=f"Transfer to {receiver.account_number}"
            )

            Transaction.objects.create(
                account=receiver,
                transfer=transfer,
                transaction_type="CREDIT",
                amount=amount,
                balance_after=receiver.balance,
                description=f"Transfer from {sender.account_number}"
            )

            daily.total_transferred += amount
            daily.save()

            AuditLog.objects.create(
                user=request.user,
                action="TRANSFER_COMPLETED",
                ip_address=request.META.get("REMOTE_ADDR"),
                metadata={
                    "to": receiver.account_number,
                    "amount": str(amount)
                }
            )

        return Response({
            "message": "Transfer successful",
            "reference": str(transfer.reference)
        })
        
class TransactionHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):

        try:
            profile = CustomerProfile.objects.get(user=request.user)
            account = Account.objects.get(customer=profile)
        except:
            return Response({"error": "Account not found"}, status=404)

        transactions = Transaction.objects.filter(account=account).order_by("-timestamp")

        data = []
        for t in transactions:
            data.append({
                "type": t.transaction_type,
                "amount": t.amount,
                "balance_after": t.balance_after,
                "description": t.description,
                "timestamp": t.timestamp
            })

        return Response(data)
    
    

class LoginView(APIView):
    permission_classes = [] 

    def post(self, request):
        username = request.data.get("username")
        password = request.data.get("password")

        if not username or not password:
            return Response({"error": "Username and password required"}, status=400)

        user = authenticate(username=username, password=password)

        if user is None:
            return Response({"error": "Invalid credentials"}, status=401)

        # Generate JWT token
        refresh = RefreshToken.for_user(user)
        access_token = str(refresh.access_token)

        return Response({
            "access": access_token,
            "refresh": str(refresh)
        })
        
class TransferHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            profile = CustomerProfile.objects.get(user=request.user)
            account = Account.objects.get(customer=profile)
        except (CustomerProfile.DoesNotExist, Account.DoesNotExist):
            return Response({"error": "Account not found"}, status=404)

        # Correct query using Q from django.db.models
        transfers = Transfer.objects.filter(
            Q(sender_account=account) | Q(receiver_account=account)
        ).order_by('-created_at')  # use created_at instead of timestamp, matches your model

        data = []
        for t in transfers:
            data.append({
                "reference": str(t.reference),
                "amount": t.amount,
                "status": t.status,
                "timestamp": t.created_at,
                "sender_account": t.sender_account.account_number,
                "receiver_account": t.receiver_account.account_number,
                "direction": "SENT" if t.sender_account == account else "RECEIVED",
            })
        return Response(data)



class ProfileSettingsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            profile = CustomerProfile.objects.get(user=request.user)
            account = Account.objects.get(customer=profile)
        except (CustomerProfile.DoesNotExist, Account.DoesNotExist):
            return Response({"error": "Profile not found"}, status=404)

        return Response({
            "username": request.user.username,
            "email": request.user.email,
            "phone_number": profile.phone_number,
            "national_id": profile.national_id,
            "address": profile.address,
            "account_type": account.account_type,
            "daily_limit": account.daily_limit,  # if you have this field
        })

    def put(self, request):
        try:
            profile = CustomerProfile.objects.get(user=request.user)
        except CustomerProfile.DoesNotExist:
            return Response({"error": "Profile not found"}, status=404)

        # Update allowed fields
        phone = request.data.get("phone_number")
        address = request.data.get("address")
        email = request.data.get("email")

        if phone:
            profile.phone_number = phone
        if address:
            profile.address = address
        if email:
            request.user.email = email
            request.user.save()

        profile.save()

        return Response({"message": "Profile updated successfully"})