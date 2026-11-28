from datetime import date
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken, TokenError
from .api import ApiView, ok, token_payload, serialize_user
from .models import DriverProfile, User


def is_admin_account(user):
    return user.is_superuser or user.groups.filter(name="Admin").exists()


def approve_pending_admin_profile(user, profile):
    if is_admin_account(user) and profile.status == DriverProfile.Status.PENDING:
        profile.status = DriverProfile.Status.APPROVED
        profile.save(update_fields=["status", "updated_at"])


class RegisterSerializer(serializers.Serializer):
    fullName = serializers.CharField(max_length=180)
    phoneNumber = serializers.CharField(max_length=32)
    password = serializers.CharField(write_only=True, min_length=8)
    gender = serializers.IntegerField(required=False, min_value=1, max_value=2)
    dateOfBirth = serializers.DateField(required=False)

    def validate_phoneNumber(self, value):
        normalized = value.strip()
        if User.objects.filter(phone=normalized, is_deleted=False).exists():
            raise serializers.ValidationError("An account with this phone number already exists.")
        return normalized

    def validate_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value

    def validate_dateOfBirth(self, value):
        if value >= date.today():
            raise serializers.ValidationError("Date of birth must be in the past.")
        return value


class RegisterView(ApiView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        user = User.objects.create_user(
            phone=values["phoneNumber"], password=values["password"],
            full_name=values["fullName"], gender=values.get("gender"), date_of_birth=values.get("dateOfBirth"),
        )
        return ok(token_payload(user, RefreshToken.for_user(user)), status=status.HTTP_201_CREATED)


class LoginView(ApiView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        phone = str(request.data.get("phoneNumber", "")).strip()
        user = authenticate(request, phone=phone, password=request.data.get("password", ""))
        if user is None or user.is_deleted or not user.is_active:
            return ok({"message": "Invalid phone number or password."}, status=status.HTTP_401_UNAUTHORIZED)
        return ok(token_payload(user, RefreshToken.for_user(user)))


class RefreshView(ApiView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        raw_token = request.data.get("token") or request.data.get("refreshToken")
        if not raw_token:
            return ok({"message": "A refresh token is required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            old = RefreshToken(raw_token)
            user = User.objects.get(pk=old["user_id"], is_active=True, is_deleted=False)
            old.blacklist()
            return ok(token_payload(user, RefreshToken.for_user(user)))
        except (TokenError, User.DoesNotExist, KeyError):
            return ok({"message": "Refresh token is invalid or expired."}, status=status.HTTP_401_UNAUTHORIZED)


class LogoutView(ApiView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw_token = request.data.get("token") or request.data.get("refreshToken")
        if raw_token:
            try:
                RefreshToken(raw_token).blacklist()
            except TokenError:
                pass
        return ok(None, status=status.HTTP_204_NO_CONTENT)


class LogoutAllView(ApiView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken
        for token in OutstandingToken.objects.filter(user=request.user):
            BlacklistedToken.objects.get_or_create(token=token)
        return ok(None, status=status.HTTP_204_NO_CONTENT)


class ProfileView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return ok(serialize_user(request.user))


class DriverProfileView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = getattr(request.user, "driver_profile", None)
        if profile is None:
            return ok(None)
        approve_pending_admin_profile(request.user, profile)
        return ok({"id": profile.id, "status": profile.status, "licenseExpiryDate": profile.license_expiry_date})

    def post(self, request, user_id=None):
        profile, created = DriverProfile.objects.get_or_create(user=request.user)
        approve_pending_admin_profile(request.user, profile)
        expiry = next((value for key, value in request.data.items() if key.lower() == "licenseexpirydate"), None)
        if expiry:
            profile.license_expiry_date = expiry
        for field, aliases in {
            "profile_photo": ("DriverProfilePhoto", "driverProfilePhoto"),
            "driver_license_front": ("DriverLicenseFront", "driverLicenseFront"),
            "driver_license_back": ("DriverLicenseBack", "driverLicenseBack"),
        }.items():
            uploaded = next((request.FILES.get(key) for key in aliases if request.FILES.get(key)), None)
            if uploaded:
                if uploaded.size > 10 * 1024 * 1024:
                    return ok({"message": "Each uploaded file must be under 10 MB."}, status=status.HTTP_400_BAD_REQUEST)
                setattr(profile, field, uploaded)
        profile.save()
        return ok({"id": profile.id, "status": profile.status}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class CarProfileView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = getattr(request.user, "driver_profile", None)
        car = getattr(profile, "car", None) if profile else None
        if car is None:
            return ok(None)
        return ok({"id": car.id, "model": car.model, "color": car.color, "plate": car.plate, "numOfSeats": car.num_of_seats})

    def post(self, request, user_id=None):
        from .models import Car, DriverProfile
        profile, _ = DriverProfile.objects.get_or_create(user=request.user)
        values = {str(key).lower(): value for key, value in request.data.items()}
        car, _ = Car.objects.get_or_create(driver=profile, defaults={
            "model": values.get("model", "").strip(),
            "color": values.get("color", "").strip(),
            "plate": values.get("plate", "").strip(),
            "num_of_seats": values.get("numofseats", values.get("num_of_seats", 1)),
        })
        expiry = values.get("licenseexpirydate")
        if expiry:
            car.license_expiry_date = expiry
        for field, aliases in {
            "car_photo": ("CarPhoto", "carPhoto"),
            "car_license_front": ("CarLicenseFront", "carLicenseFront"),
            "car_license_back": ("CarLicenseBack", "carLicenseBack"),
        }.items():
            uploaded = next((request.FILES.get(key) for key in aliases if request.FILES.get(key)), None)
            if uploaded:
                if uploaded.size > 10 * 1024 * 1024:
                    return ok({"message": "Each uploaded file must be under 10 MB."}, status=status.HTTP_400_BAD_REQUEST)
                setattr(car, field, uploaded)
        car.save()
        return ok({"id": car.id, "model": car.model, "color": car.color, "plate": car.plate, "numOfSeats": car.num_of_seats}, status=status.HTTP_201_CREATED)


class PublicDriverProfileView(ApiView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, user_id):
        from .models import DriverProfile
        try:
            profile = DriverProfile.objects.select_related("user").get(user_id=user_id, status=DriverProfile.Status.APPROVED)
        except DriverProfile.DoesNotExist:
            return ok({"message": "Driver profile not found."}, status=status.HTTP_404_NOT_FOUND)
        return ok({"userId": str(profile.user_id), "fullName": profile.user.full_name, "status": profile.status})


class ApproveDriverView(ApiView):
    permission_classes = [IsAuthenticated]

    def post(self, request, driver_id, action):
        from .models import DriverProfile
        if not (request.user.is_staff or request.user.is_superuser):
            return ok({"message": "Administrator access is required."}, status=status.HTTP_403_FORBIDDEN)
        try:
            profile = DriverProfile.objects.get(user_id=driver_id)
        except DriverProfile.DoesNotExist:
            return ok({"message": "Driver profile not found."}, status=status.HTTP_404_NOT_FOUND)
        profile.status = DriverProfile.Status.APPROVED if action == "approve" else DriverProfile.Status.REJECTED
        profile.save(update_fields=["status", "updated_at"])
        return ok({"userId": str(profile.user_id), "status": profile.status})


class PendingDriversView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .models import DriverProfile
        if not (request.user.is_staff or request.user.is_superuser):
            return ok({"message": "Administrator access is required."}, status=status.HTTP_403_FORBIDDEN)
        rows = DriverProfile.objects.filter(status=DriverProfile.Status.PENDING).select_related("user").order_by("created_at")
        return ok([{"userId": str(row.user_id), "fullName": row.user.full_name, "phoneNumber": row.user.phone, "status": row.status} for row in rows])


class ChangePasswordView(ApiView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        old_password = request.data.get("oldPassword", "")
        new_password = request.data.get("newPassword", "")
        if not request.user.check_password(old_password):
            return ok({"message": "The current password is incorrect."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            validate_password(new_password, user=request.user)
        except DjangoValidationError as exc:
            return ok({"message": "The new password does not meet the security requirements.", "errors": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        request.user.set_password(new_password)
        request.user.save(update_fields=["password"])
        return ok({"updated": True})
