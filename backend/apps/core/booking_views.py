from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from .api import ApiView, ok
from .models import Booking, Notification, Ride
from .ride_views import ride_json

BOOKING_STATUS_VALUES = {
    Booking.Status.PENDING: 0,
    Booking.Status.ACCEPTED: 1,
    Booking.Status.DECLINED: 2,
    Booking.Status.CANCELLED: 3,
    Booking.Status.COMPLETED: 4,
}


def booking_json(booking):
    ride = booking.ride
    return {
        "bookingId": booking.pk,
        "rideId": booking.ride_id,
        "status": BOOKING_STATUS_VALUES[booking.status],
        "bookedAt": booking.booked_at.isoformat(),
        "departureTime": ride.departure_time.isoformat(),
        "seats": booking.num_of_seats,
        "totalAmount": float(ride.price_per_seat * booking.num_of_seats),
        "driverName": ride.driver.user.full_name,
        "driverUserId": str(ride.driver.user_id),
        "startAddress": ride.start_address,
        "endAddress": ride.end_address,
        "driverImg": ride.driver.user.profile_image.url if ride.driver.user.profile_image else None,
    }


def page_result(items, page=1, page_size=20):
    total = len(items)
    return {"items": items, "page": page, "pageSize": page_size, "totalCount": total, "totalPages": (total + page_size - 1) // page_size}


class BookingCollectionView(ApiView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ride_id = request.data.get("rideId")
        try:
            seats = int(request.data.get("numOfSeats", request.data.get("seats", 1)))
        except (TypeError, ValueError):
            return ok({"message": "numOfSeats must be a positive integer."}, status=status.HTTP_400_BAD_REQUEST)
        if seats < 1:
            return ok({"message": "At least one seat must be requested."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            try:
                ride = Ride.objects.select_for_update().select_related("driver__user").get(pk=ride_id)
            except (Ride.DoesNotExist, TypeError, ValueError):
                return ok({"message": "Ride not found."}, status=status.HTTP_404_NOT_FOUND)
            if ride.driver.user_id == request.user.id:
                return ok({"message": "Drivers cannot book their own ride."}, status=status.HTTP_400_BAD_REQUEST)
            if Booking.objects.filter(ride=ride, passenger=request.user, status__in=[Booking.Status.PENDING, Booking.Status.ACCEPTED]).exists():
                return ok({"message": "You already have an active booking for this ride."}, status=status.HTTP_409_CONFLICT)
            if ride.status != Ride.Status.SCHEDULED or ride.departure_time <= timezone.now():
                return ok({"message": "This ride is no longer available."}, status=status.HTTP_409_CONFLICT)
            if ride.available_seats < seats:
                return ok({"message": "There are not enough available seats."}, status=status.HTTP_409_CONFLICT)
            booking = Booking.objects.create(ride=ride, passenger=request.user, num_of_seats=seats)
            ride.available_seats -= seats
            ride.save(update_fields=["available_seats", "updated_at"])
            Notification.objects.create(
                user=ride.driver.user, category="booking_request", title="New ride request",
                body=f"{request.user.full_name} requested {seats} seat(s).", data={"bookingId": booking.pk, "rideId": ride.pk},
            )
        return ok(booking_json(booking), status=status.HTTP_201_CREATED)


class BookingDetailView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request, booking_id):
        try:
            booking = Booking.objects.select_related("ride__driver__user", "ride__preferences").get(pk=booking_id)
        except Booking.DoesNotExist:
            return ok({"message": "Booking not found."}, status=status.HTTP_404_NOT_FOUND)
        if booking.passenger_id != request.user.id and booking.ride.driver.user_id != request.user.id:
            return ok({"message": "You cannot view this booking."}, status=status.HTTP_403_FORBIDDEN)
        return ok(booking_json(booking))


class UserBookingsView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request, period):
        qs = Booking.objects.filter(passenger=request.user).select_related("ride__driver__user", "ride__preferences").order_by("-booked_at")
        if period == "upcoming":
            qs = qs.filter(ride__departure_time__gte=timezone.now()).exclude(status__in=[Booking.Status.CANCELLED, Booking.Status.DECLINED])
        else:
            qs = qs.filter(ride__departure_time__lt=timezone.now()) | qs.filter(status__in=[Booking.Status.CANCELLED, Booking.Status.DECLINED, Booking.Status.COMPLETED])
        page = max(int(request.query_params.get("Page", request.query_params.get("page", 1))), 1)
        size = min(max(int(request.query_params.get("PageSize", request.query_params.get("pageSize", 20))), 1), 100)
        total = qs.count()
        rows = list(qs[(page - 1) * size:page * size])
        return ok({"items": [booking_json(item) for item in rows], "page": page, "pageSize": size, "totalCount": total, "totalPages": (total + size - 1) // size})


class DriverBookingRequestsView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Booking.objects.filter(ride__driver__user=request.user, status=Booking.Status.PENDING).select_related("ride__driver__user", "ride__preferences", "passenger").order_by("booked_at")
        return ok(page_result([booking_json(item) for item in qs[:100]], page_size=100))


class BookingActionView(ApiView):
    permission_classes = [IsAuthenticated]

    def post(self, request, booking_id, action):
        if action not in {"accept", "decline", "cancel"}:
            return ok({"message": "Booking action not found."}, status=status.HTTP_404_NOT_FOUND)
        with transaction.atomic():
            try:
                booking = Booking.objects.select_for_update().select_related("ride__driver__user", "passenger").get(pk=booking_id)
                ride = Ride.objects.select_for_update().get(pk=booking.ride_id)
            except Booking.DoesNotExist:
                return ok({"message": "Booking not found."}, status=status.HTTP_404_NOT_FOUND)
            if action in {"accept", "decline"}:
                if ride.driver.user_id != request.user.id:
                    return ok({"message": "Only the ride's driver can update this request."}, status=status.HTTP_403_FORBIDDEN)
                if booking.status != Booking.Status.PENDING:
                    return ok({"message": "Only pending bookings can be accepted or declined."}, status=status.HTTP_409_CONFLICT)
                if action == "accept":
                    booking.status = Booking.Status.ACCEPTED
                else:
                    booking.status = Booking.Status.DECLINED
                    ride.available_seats += booking.num_of_seats
                    ride.save(update_fields=["available_seats", "updated_at"])
                Notification.objects.create(user=booking.passenger, category=f"booking_{booking.status}", title=f"Booking {booking.status}", body=f"Your booking request was {booking.status}.", data={"bookingId": booking.pk, "rideId": ride.pk})
            else:
                if booking.passenger_id != request.user.id and ride.driver.user_id != request.user.id:
                    return ok({"message": "You cannot cancel this booking."}, status=status.HTTP_403_FORBIDDEN)
                if booking.status not in {Booking.Status.PENDING, Booking.Status.ACCEPTED}:
                    return ok({"message": "This booking cannot be cancelled in its current state."}, status=status.HTTP_409_CONFLICT)
                booking.status = Booking.Status.CANCELLED
                booking.cancelled_at = timezone.now()
                ride.available_seats = min(ride.total_seats, ride.available_seats + booking.num_of_seats)
                ride.save(update_fields=["available_seats", "updated_at"])
            booking.save(update_fields=["status", "cancelled_at", "updated_at"])
        return ok({"bookingId": booking.pk, "status": BOOKING_STATUS_VALUES[booking.status]})
