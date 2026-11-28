from datetime import datetime
from math import asin, cos, radians, sin, sqrt
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from .api import ApiView, ok
from .models import DriverProfile, Ride, RidePreferences


def as_float(request, *keys):
    lowered = {key.lower(): value for key, value in request.query_params.items()}
    for key in keys:
        value = lowered.get(key.lower())
        if value not in (None, ""):
            try:
                return float(value)
            except ValueError:
                return None
    return None


def haversine_km(lat1, lon1, lat2, lon2):
    delta_lat = radians(lat2 - lat1)
    delta_lon = radians(lon2 - lon1)
    value = sin(delta_lat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(delta_lon / 2) ** 2
    return 6371 * 2 * asin(sqrt(value))


RIDE_STATUS_VALUES = {
    Ride.Status.SCHEDULED: 0,
    Ride.Status.CHECKED_IN: 1,
    Ride.Status.IN_PROGRESS: 2,
    Ride.Status.COMPLETED: 3,
    Ride.Status.CANCELLED: 4,
}


def ride_json(ride):
    preferences = getattr(ride, "preferences", None)
    return {
        "rideId": ride.pk,
        "driverUserId": str(ride.driver.user_id),
        "driverName": ride.driver.user.full_name,
        "driverImgUrl": ride.driver.user.profile_image.url if ride.driver.user.profile_image else "",
        "startAddress": ride.start_address,
        "endAddress": ride.end_address,
        "startLatitude": float(ride.start_latitude),
        "startLongitude": float(ride.start_longitude),
        "endLatitude": float(ride.end_latitude),
        "endLongitude": float(ride.end_longitude),
        "departureTime": ride.departure_time.isoformat(),
        "totalSeats": ride.total_seats,
        "availableSeats": ride.available_seats,
        "pricePerSeat": float(ride.price_per_seat),
        "waitingTimeMinutes": ride.waiting_time_minutes,
        "status": RIDE_STATUS_VALUES[ride.status],
        "musicAllowed": preferences.music_allowed if preferences else False,
        "noSmoking": preferences.no_smoking if preferences else True,
        "petsWelcomed": preferences.pets_welcomed if preferences else False,
        "openToConversation": preferences.open_to_conversation if preferences else True,
    }


class RideSearchView(ApiView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        now = timezone.now()
        qs = Ride.objects.select_related("driver__user", "preferences").filter(status=Ride.Status.SCHEDULED, available_seats__gt=0, departure_time__gte=now)
        start_lat = as_float(request, "Criteria.StartLatitude", "startLatitude")
        start_lon = as_float(request, "Criteria.StartLongitude", "startLongitude")
        end_lat = as_float(request, "Criteria.EndLatitude", "endLatitude")
        end_lon = as_float(request, "Criteria.EndLongitude", "endLongitude")
        if start_lat is not None and start_lon is not None:
            qs = qs.filter(start_latitude__range=(start_lat - 0.45, start_lat + 0.45), start_longitude__range=(start_lon - 0.55, start_lon + 0.55))
        if end_lat is not None and end_lon is not None:
            qs = qs.filter(end_latitude__range=(end_lat - 0.45, end_lat + 0.45), end_longitude__range=(end_lon - 0.55, end_lon + 0.55))
        raw_date = request.query_params.get("Criteria.DepartureTime") or request.query_params.get("departureTime")
        if raw_date:
            try:
                target = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                if timezone.is_naive(target):
                    target = timezone.make_aware(target)
                qs = qs.filter(departure_time__date=target.date())
            except ValueError:
                pass
        page = max(int(request.query_params.get("Page", request.query_params.get("page", 1))), 1)
        page_size = min(max(int(request.query_params.get("PageSize", request.query_params.get("pageSize", 20))), 1), 100)
        total = qs.count()
        items = [ride_json(ride) for ride in qs.order_by("departure_time")[(page - 1) * page_size:page * page_size]]
        return ok({"items": items, "page": page, "pageSize": page_size, "totalCount": total, "totalPages": (total + page_size - 1) // page_size})


class RideCollectionView(ApiView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        try:
            profile = request.user.driver_profile
            if profile.status != DriverProfile.Status.APPROVED:
                return ok({"message": "An approved driver profile is required to publish a ride."}, status=status.HTTP_403_FORBIDDEN)
            if not hasattr(profile, "car"):
                return ok({"message": "Register a car before publishing a ride."}, status=status.HTTP_400_BAD_REQUEST)
            data = request.data
            coordinates = [float(data[key]) for key in ("startLatitude", "startLongitude", "endLatitude", "endLongitude")]
            if not (-90 <= coordinates[0] <= 90 and -180 <= coordinates[1] <= 180 and -90 <= coordinates[2] <= 90 and -180 <= coordinates[3] <= 180):
                return ok({"message": "Ride coordinates are outside valid latitude/longitude ranges."}, status=status.HTTP_400_BAD_REQUEST)
            departure_time = parse_datetime(str(data["departureTime"]))
            if departure_time is None:
                return ok({"message": "departureTime must be a valid ISO date-time."}, status=status.HTTP_400_BAD_REQUEST)
            if timezone.is_naive(departure_time):
                departure_time = timezone.make_aware(departure_time)
            if departure_time <= timezone.now():
                return ok({"message": "departureTime must be in the future."}, status=status.HTTP_400_BAD_REQUEST)
            total_seats = int(data["totalSeats"])
            if total_seats < 1 or total_seats > profile.car.num_of_seats:
                return ok({"message": "totalSeats must be positive and cannot exceed the registered car capacity."}, status=status.HTTP_400_BAD_REQUEST)
            price = float(data["pricePerSeat"])
            if price < 0:
                return ok({"message": "pricePerSeat cannot be negative."}, status=status.HTTP_400_BAD_REQUEST)
            if not str(data.get("startAddress", "")).strip() or not str(data.get("endAddress", "")).strip():
                return ok({"message": "Start and destination addresses are required."}, status=status.HTTP_400_BAD_REQUEST)
            ride = Ride.objects.create(
                driver=profile,
                start_latitude=float(data["startLatitude"]),
                start_longitude=float(data["startLongitude"]),
                start_address=str(data["startAddress"]).strip(),
                end_latitude=float(data["endLatitude"]),
                end_longitude=float(data["endLongitude"]),
                end_address=str(data["endAddress"]).strip(),
                departure_time=departure_time,
                total_seats=total_seats,
                available_seats=total_seats,
                price_per_seat=price,
                waiting_time_minutes=int(data.get("waitingTimeMinutes", 0)),
            )
            preferences = data.get("ridePreferences") or {}
            RidePreferences.objects.create(ride=ride, **{
                "music_allowed": preferences.get("musicAllowed", False),
                "no_smoking": preferences.get("noSmoking", True),
                "pets_welcomed": preferences.get("petsWelcomed", False),
                "open_to_conversation": preferences.get("openToConversation", True),
            })
            return ok(ride_json(ride), status=status.HTTP_201_CREATED)
        except (KeyError, TypeError, ValueError) as exc:
            return ok({"message": f"Invalid ride data: {exc}"}, status=status.HTTP_400_BAD_REQUEST)


class RideDetailView(ApiView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, ride_id):
        try:
            ride = Ride.objects.select_related("driver__user", "preferences").get(pk=ride_id)
        except Ride.DoesNotExist:
            return ok({"message": "Ride not found."}, status=status.HTTP_404_NOT_FOUND)
        return ok(ride_json(ride))


class DriverRidesView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request, period):
        if not hasattr(request.user, "driver_profile"):
            return ok({"items": [], "page": 1, "pageSize": 20, "totalCount": 0, "totalPages": 0})
        qs = Ride.objects.filter(driver=request.user.driver_profile)
        if period == "upcoming":
            qs = qs.filter(departure_time__gte=timezone.now()).exclude(status=Ride.Status.CANCELLED)
        else:
            qs = qs.filter(departure_time__lt=timezone.now()) | qs.filter(status__in=[Ride.Status.COMPLETED, Ride.Status.CANCELLED])
        qs = qs.select_related("driver__user", "preferences").order_by("-departure_time")
        items = [ride_json(ride) for ride in qs[:100]]
        return ok({"items": items, "page": 1, "pageSize": 100, "totalCount": len(items), "totalPages": 1 if items else 0})


class RideActionView(ApiView):
    permission_classes = [IsAuthenticated]

    def post(self, request, ride_id, action):
        with transaction.atomic():
            try:
                ride = Ride.objects.select_for_update().select_related("driver").get(pk=ride_id)
            except Ride.DoesNotExist:
                return ok({"message": "Ride not found."}, status=status.HTTP_404_NOT_FOUND)
            if ride.driver.user_id != request.user.id:
                return ok({"message": "Only the ride's driver can perform this action."}, status=status.HTTP_403_FORBIDDEN)
            transitions = {
                "cancel": (Ride.Status.SCHEDULED, Ride.Status.CANCELLED, "cancelled_at"),
                "check-in": (Ride.Status.SCHEDULED, Ride.Status.CHECKED_IN, "checked_in_at"),
                "start": (Ride.Status.CHECKED_IN, Ride.Status.IN_PROGRESS, "started_at"),
                "end": (Ride.Status.IN_PROGRESS, Ride.Status.COMPLETED, "ended_at"),
            }
            if action not in transitions:
                return ok({"message": "Ride action not found."}, status=status.HTTP_404_NOT_FOUND)
            if action != "cancel":
                try:
                    latitude = float(request.data["latitude"])
                    longitude = float(request.data["longitude"])
                except (KeyError, TypeError, ValueError):
                    return ok({"message": "Valid latitude and longitude are required for this ride action."}, status=status.HTTP_400_BAD_REQUEST)
                if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
                    return ok({"message": "Coordinates are outside valid ranges."}, status=status.HTTP_400_BAD_REQUEST)
                target_lat = float(ride.end_latitude if action == "end" else ride.start_latitude)
                target_lon = float(ride.end_longitude if action == "end" else ride.start_longitude)
                if haversine_km(latitude, longitude, target_lat, target_lon) > 1:
                    return ok({"message": "The driver must be within 1 km of the ride checkpoint."}, status=status.HTTP_400_BAD_REQUEST)
            expected, target, timestamp = transitions[action]
            if ride.status != expected:
                return ok({"message": f"Cannot {action} a ride in state {ride.status}."}, status=status.HTTP_409_CONFLICT)
            ride.status = target
            setattr(ride, timestamp, timezone.now())
            ride.save(update_fields=["status", timestamp, "updated_at"])
            if action in {"cancel", "end"}:
                from .models import Booking, Notification
                active_statuses = [Booking.Status.PENDING, Booking.Status.ACCEPTED] if action == "cancel" else [Booking.Status.ACCEPTED]
                active_bookings = ride.bookings.select_for_update().filter(status__in=active_statuses)
                for booking in active_bookings:
                    if action == "cancel":
                        booking.status = Booking.Status.CANCELLED
                        booking.cancelled_at = timezone.now()
                        notification = ("ride_cancelled", "Ride cancelled", "The driver cancelled this ride.")
                        booking.save(update_fields=["status", "cancelled_at", "updated_at"])
                    else:
                        booking.status = Booking.Status.COMPLETED
                        notification = ("ride_completed", "Ride completed", "Your ride has been marked as completed.")
                        booking.save(update_fields=["status", "updated_at"])
                    Notification.objects.create(user=booking.passenger, category=notification[0], title=notification[1], body=notification[2], data={"rideId": ride.pk, "bookingId": booking.pk})
        return ok({"rideId": ride.pk, "status": RIDE_STATUS_VALUES[ride.status]})
