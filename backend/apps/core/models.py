import uuid
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, phone, password=None, **extra_fields):
        if not phone:
            raise ValueError("A phone number is required")
        user = self.model(phone=phone.strip(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(phone, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Gender(models.IntegerChoices):
        MALE = 1, "Male"
        FEMALE = 2, "Female"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(max_length=32, unique=True)
    full_name = models.CharField(max_length=180)
    gender = models.PositiveSmallIntegerField(choices=Gender.choices, null=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    profile_image = models.FileField(upload_to="profiles/", null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = ["full_name"]
    objects = UserManager()

    def __str__(self):
        return self.phone


class DriverProfile(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        SUSPENDED = "suspended", "Suspended"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="driver_profile")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    license_expiry_date = models.DateField(null=True, blank=True)
    profile_photo = models.FileField(upload_to="drivers/", null=True, blank=True)
    driver_license_front = models.FileField(upload_to="drivers/licenses/", null=True, blank=True)
    driver_license_back = models.FileField(upload_to="drivers/licenses/", null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)


class Car(models.Model):
    driver = models.OneToOneField(DriverProfile, on_delete=models.CASCADE, related_name="car")
    model = models.CharField(max_length=120)
    color = models.CharField(max_length=60)
    plate = models.CharField(max_length=32, unique=True)
    num_of_seats = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(9)])
    license_expiry_date = models.DateField(null=True, blank=True)
    car_photo = models.FileField(upload_to="cars/", null=True, blank=True)
    car_license_front = models.FileField(upload_to="cars/licenses/", null=True, blank=True)
    car_license_back = models.FileField(upload_to="cars/licenses/", null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)


class Ride(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        CHECKED_IN = "checked_in", "Checked in"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    driver = models.ForeignKey(DriverProfile, on_delete=models.PROTECT, related_name="rides")
    start_latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    start_longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-180), MaxValueValidator(180)])
    start_address = models.CharField(max_length=300)
    end_latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    end_longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-180), MaxValueValidator(180)])
    end_address = models.CharField(max_length=300)
    departure_time = models.DateTimeField(db_index=True)
    total_seats = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    available_seats = models.PositiveSmallIntegerField(validators=[MinValueValidator(0)])
    price_per_seat = models.DecimalField(max_digits=18, decimal_places=2, validators=[MinValueValidator(0)])
    waiting_time_minutes = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SCHEDULED, db_index=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "departure_time"]),
            models.Index(fields=["start_latitude", "start_longitude", "departure_time"]),
            models.Index(fields=["end_latitude", "end_longitude", "departure_time"]),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(total_seats__gt=0), name="ride_total_seats_positive"),
            models.CheckConstraint(condition=models.Q(available_seats__lte=models.F("total_seats")), name="ride_available_not_over_total"),
            models.CheckConstraint(condition=models.Q(price_per_seat__gte=0), name="ride_price_not_negative"),
        ]


class RidePreferences(models.Model):
    ride = models.OneToOneField(Ride, on_delete=models.CASCADE, related_name="preferences")
    music_allowed = models.BooleanField(default=False)
    no_smoking = models.BooleanField(default=True)
    pets_welcomed = models.BooleanField(default=False)
    open_to_conversation = models.BooleanField(default=True)


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        CHECKED_IN = "checked_in", "Checked in"
        STARTED = "started", "Started"
        DECLINED = "declined", "Declined"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"
        COMPLETED = "completed", "Completed"

    ride = models.ForeignKey(Ride, on_delete=models.PROTECT, related_name="bookings")
    passenger = models.ForeignKey(User, on_delete=models.PROTECT, related_name="ride_bookings")
    num_of_seats = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    booked_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["passenger", "status", "booked_at"]), models.Index(fields=["ride", "status"])]
        constraints = [models.CheckConstraint(condition=models.Q(num_of_seats__gt=0), name="booking_seats_positive")]


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    category = models.CharField(max_length=60)
    title = models.CharField(max_length=180)
    body = models.TextField(blank=True)
    data = models.JSONField(default=dict, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)


class Review(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="review")
    driver = models.ForeignKey(DriverProfile, on_delete=models.CASCADE, related_name="reviews")
    stars = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text_review = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)


class ColocationListing(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        PAUSED = "paused", "Paused"
        CLOSED = "closed", "Closed"

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="colocation_listings")
    title = models.CharField(max_length=180)
    description = models.TextField()
    city = models.CharField(max_length=100, db_index=True)
    neighborhood = models.CharField(max_length=120, blank=True)
    monthly_rent = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    available_rooms = models.PositiveSmallIntegerField(default=1)
    move_in_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PUBLISHED, db_index=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)


class ColocationRoom(models.Model):
    listing = models.ForeignKey(ColocationListing, on_delete=models.CASCADE, related_name="rooms")
    title = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    monthly_rent = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    is_available = models.BooleanField(default=True)


class ColocationRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    listing = models.ForeignKey(ColocationListing, on_delete=models.CASCADE, related_name="requests")
    room = models.ForeignKey(ColocationRoom, on_delete=models.SET_NULL, null=True, blank=True, related_name="requests")
    applicant = models.ForeignKey(User, on_delete=models.CASCADE, related_name="colocation_requests")
    message = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["listing", "applicant"], condition=models.Q(status="pending"), name="one_pending_request_per_listing_user")]


class RoommateProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="roommate_profile")
    city = models.CharField(max_length=100, db_index=True)
    min_monthly_budget = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    max_monthly_budget = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    move_in_date = models.DateField(null=True, blank=True)
    bio = models.TextField(blank=True)
    lifestyle_preferences = models.JSONField(default=dict, blank=True)
    discoverable = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(max_monthly_budget__gte=models.F("min_monthly_budget")), name="roommate_max_budget_not_below_min")]


class RoommateRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="roommate_requests_sent")
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="roommate_requests_received")
    message = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["sender", "recipient"], condition=models.Q(status="pending"), name="one_pending_roommate_request_pair")]


class UserWallet(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="wallet")
    balance = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    locked_balance = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)


class WalletTransaction(models.Model):
    wallet = models.ForeignKey(UserWallet, on_delete=models.CASCADE, related_name="transactions")
    transaction_type = models.CharField(max_length=40)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    balance_before = models.DecimalField(max_digits=18, decimal_places=2)
    balance_after = models.DecimalField(max_digits=18, decimal_places=2)
    status = models.CharField(max_length=24, default="completed")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now)


class Report(models.Model):
    class Reason(models.TextChoices):
        SPAM = "spam", "Spam"
        HARASSMENT = "harassment", "Harassment"
        FRAUD = "fraud", "Fraud"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RESOLVED = "resolved", "Resolved"
        REJECTED = "rejected", "Rejected"

    reporter = models.ForeignKey(User, on_delete=models.PROTECT, related_name="reports_made")
    reported_user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="reports_received")
    reason = models.CharField(max_length=24, choices=Reason.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    description = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["reported_user", "status", "created_at"])]


class Ban(models.Model):
    driver_profile = models.ForeignKey(DriverProfile, on_delete=models.PROTECT, related_name="bans")
    banned_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="bans_issued")
    reason = models.CharField(max_length=24, choices=Report.Reason.choices)
    banned_from = models.DateTimeField(default=timezone.now)
    banned_until = models.DateTimeField(null=True, blank=True)
    previous_driver_status = models.CharField(max_length=16, blank=True)
    description = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["driver_profile", "banned_until"])]

    @property
    def is_active(self):
        now = timezone.now()
        return self.banned_from <= now and (self.banned_until is None or self.banned_until > now)
