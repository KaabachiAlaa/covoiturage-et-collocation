from datetime import datetime, timedelta
from django.db.models import Avg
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
        "driverRate": float(ride.driver_rate) if getattr(ride, "driver_rate", None) is not None else None,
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

    def get(self, request):
        now = timezone.now()
        request_time = now
        qs = Ride.objects.select_related("driver__user", "preferences").annotate(driver_rate=Avg("driver__reviews__stars")).filter(status=Ride.Status.SCHEDULED, driver__status=DriverProfile.Status.APPROVED, available_seats__gt=0, departure_time__gte=now)
        if getattr(request.user, "is_authenticated", False):
            qs = qs.exclude(driver__user=request.user)
        start_lat = as_float(request, "Criteria.StartLatitude", "startLatitude")
        start_lon = as_float(request, "Criteria.StartLongitude", "startLongitude")
        end_lat = as_float(request, "Criteria.EndLatitude", "endLatitude")
        end_lon = as_float(request, "Criteria.EndLongitude", "endLongitude")
        criteria_seats = as_float(request, "Criteria.Seats", "seats")
        minimum_seats = max(int(criteria_seats or 1), 1)
        qs = qs.filter(available_seats__gte=minimum_seats)

        raw_date = request.query_params.get("Criteria.DepartureTime") or request.query_params.get("departureTime")
        if raw_date:
            target = parse_datetime(raw_date.replace("Z", "+00:00"))
            if target is None:
                return ok({"message": "Departure time must be a valid ISO date-time."}, status=status.HTTP_400_BAD_REQUEST)
            if timezone.is_naive(target):
                target = timezone.make_aware(target)
            request_time = target
            qs = qs.filter(departure_time__gte=target - timedelta(days=2), departure_time__lt=target + timedelta(days=3))

        radius_km = 10.0
        for latitude, longitude, prefix in (
            (start_lat, start_lon, "start"),
            (end_lat, end_lon, "end"),
        ):
            if latitude is None or longitude is None:
                continue
            if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
                return ok({"message": "Search coordinates are outside valid latitude/longitude ranges."}, status=status.HTTP_400_BAD_REQUEST)
            latitude_delta = radius_km / 111.0
            longitude_delta = radius_km / max(111.0 * abs(cos(radians(latitude))), 0.01)
            qs = qs.filter(**{
                f"{prefix}_latitude__range": (latitude - latitude_delta, latitude + latitude_delta),
                f"{prefix}_longitude__range": (longitude - longitude_delta, longitude + longitude_delta),
            })

        candidates = list(qs)
        if start_lat is not None and start_lon is not None:
            candidates = [ride for ride in candidates if haversine_km(start_lat, start_lon, float(ride.start_latitude), float(ride.start_longitude)) <= radius_km]
        if end_lat is not None and end_lon is not None:
            candidates = [ride for ride in candidates if haversine_km(end_lat, end_lon, float(ride.end_latitude), float(ride.end_longitude)) <= radius_km]

        raw_filter = request.query_params.get("Filters") or request.query_params.get("filters")
        descending = str(request.query_params.get("SortDescending", request.query_params.get("sortDescending", "false"))).lower() == "true"
        has_criteria = any(value is not None for value in (start_lat, start_lon, end_lat, end_lon)) or bool(raw_date)
        if has_criteria:
            def sort_key(ride):
                start_distance = haversine_km(start_lat, start_lon, float(ride.start_latitude), float(ride.start_longitude)) if start_lat is not None and start_lon is not None else 0
                end_distance = haversine_km(end_lat, end_lon, float(ride.end_latitude), float(ride.end_longitude)) if end_lat is not None and end_lon is not None else 0
                filter_name = (raw_filter or "").lower()
                if filter_name == "cheapest":
                    secondary = float(ride.price_per_seat)
                elif filter_name == "highestrate":
                    secondary = float(getattr(ride, "driver_rate", 0) or 0)
                else:
                    secondary = ride.departure_time.timestamp()
                if descending:
                    secondary = -secondary
                return (abs((ride.departure_time - request_time).total_seconds()), start_distance + end_distance, secondary)
            candidates.sort(key=sort_key)
        elif raw_filter and raw_filter.lower() == "cheapest":
            candidates.sort(key=lambda ride: ride.price_per_seat, reverse=descending)
        elif raw_filter and raw_filter.lower() == "highestrate":
            candidates.sort(key=lambda ride: float(getattr(ride, "driver_rate", 0) or 0), reverse=descending)
        else:
            candidates.sort(key=lambda ride: ride.departure_time, reverse=descending)
        try:
            page = max(int(request.query_params.get("Page", request.query_params.get("page", 1))), 1)
            page_size = min(max(int(request.query_params.get("PageSize", request.query_params.get("pageSize", 20))), 1), 100)
        except (TypeError, ValueError):
            return ok({"message": "Page and pageSize must be integers."}, status=status.HTTP_400_BAD_REQUEST)
        total = len(candidates)
        items = [ride_json(ride) for ride in candidates[(page - 1) * page_size:page * page_size]]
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
            ride = Ride.objects.select_related("driver__user", "preferences").get(pk=ride_id, driver__status=DriverProfile.Status.APPROVED)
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
                if haversine_km(latitude, longitude, target_lat, target_lon) > 0.2:
                    return ok({"message": "The driver must be within 200 metres of the ride checkpoint."}, status=status.HTTP_400_BAD_REQUEST)
            now = timezone.now()
            if action == "check-in":
                ideal_arrival = ride.departure_time - timedelta(minutes=ride.waiting_time_minutes)
                if now < ideal_arrival - timedelta(minutes=7):
                    return ok({"message": "You arrived too early to check in."}, status=status.HTTP_409_CONFLICT)
            if action == "start" and now >= ride.departure_time + timedelta(minutes=10):
                from .models import Booking, Notification
                ride.status = Ride.Status.CANCELLED
                ride.cancelled_at = now
                ride.save(update_fields=["status", "cancelled_at", "updated_at"])
                for booking in ride.bookings.select_for_update().filter(status__in=[Booking.Status.PENDING, Booking.Status.ACCEPTED, Booking.Status.CHECKED_IN]):
                    booking.status = Booking.Status.CANCELLED
                    booking.cancelled_at = now
                    booking.save(update_fields=["status", "cancelled_at", "updated_at"])
                    Notification.objects.create(user=booking.passenger, category="ride_cancelled", title="Ride cancelled", body="The driver did not start the ride before the deadline.", data={"rideId": ride.pk, "bookingId": booking.pk})
                return ok({"message": "Ride was cancelled because the start deadline passed."}, status=status.HTTP_409_CONFLICT)
            expected, target, timestamp = transitions[action]
            if ride.status != expected:
                return ok({"message": f"Cannot {action} a ride in state {ride.status}."}, status=status.HTTP_409_CONFLICT)
            ride.status = target
            setattr(ride, timestamp, timezone.now())
            ride.save(update_fields=["status", timestamp, "updated_at"])
            from .models import Booking, Notification
            booking_transitions = {
                "cancel": ([Booking.Status.PENDING, Booking.Status.ACCEPTED], Booking.Status.CANCELLED, "ride_cancelled", "Ride cancelled", "The driver cancelled this ride."),
                "check-in": ([Booking.Status.ACCEPTED], Booking.Status.CHECKED_IN, "driver_checked_in", "Driver arrived", "The driver has arrived at the pickup point."),
                "start": ([Booking.Status.CHECKED_IN], Booking.Status.STARTED, "ride_started", "Ride started", "The ride has started."),
                "end": ([Booking.Status.STARTED], Booking.Status.COMPLETED, "ride_completed", "Ride completed", "Your ride has been marked as completed."),
            }
            previous_statuses, booking_target, category, title, body = booking_transitions[action]
            for booking in ride.bookings.select_for_update().filter(status__in=previous_statuses):
                booking.status = booking_target
                fields = ["status", "updated_at"]
                if booking_target == Booking.Status.CANCELLED:
                    booking.cancelled_at = now
                    fields.append("cancelled_at")
                booking.save(update_fields=fields)
                Notification.objects.create(user=booking.passenger, category=category, title=title, body=body, data={"rideId": ride.pk, "bookingId": booking.pk})
        return ok({"rideId": ride.pk, "status": RIDE_STATUS_VALUES[ride.status]})
