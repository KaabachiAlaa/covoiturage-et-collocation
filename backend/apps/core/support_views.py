from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from .api import ok
from .models import Booking, Notification, Review, UserWallet


class WalletView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        wallet, _ = UserWallet.objects.get_or_create(user=request.user)
        return ok({"balance": str(wallet.balance), "lockedBalance": str(wallet.locked_balance), "currency": "TND"})


class ReviewsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, target, identifier):
        if target == "driver":
            rows = Review.objects.filter(driver_id=identifier)
        elif target == "ride":
            rows = Review.objects.filter(booking__ride_id=identifier)
        else:
            rows = Review.objects.filter(booking_id=identifier)
        return ok([self.serialize(row) for row in rows.select_related("booking__passenger", "driver__user").order_by("-created_at")])

    def post(self, request):
        try:
            booking = Booking.objects.select_related("ride__driver").get(pk=request.data.get("rideBookingId"), passenger=request.user, status=Booking.Status.COMPLETED)
        except Booking.DoesNotExist:
            return ok({"message": "A completed booking belonging to you is required."}, status=status.HTTP_400_BAD_REQUEST)
        if hasattr(booking, "review"):
            return ok({"message": "This booking has already been reviewed."}, status=status.HTTP_409_CONFLICT)
        try:
            stars = int(request.data.get("stars"))
        except (TypeError, ValueError):
            stars = 0
        if not 1 <= stars <= 5:
            return ok({"message": "stars must be between 1 and 5."}, status=status.HTTP_400_BAD_REQUEST)
        review = Review.objects.create(booking=booking, driver=booking.ride.driver, stars=stars, text_review=request.data.get("textReview", ""))
        return ok(self.serialize(review), status=status.HTTP_201_CREATED)

    @staticmethod
    def serialize(row):
        return {"id": row.pk, "stars": row.stars, "textReview": row.text_review, "createdAt": row.created_at.isoformat(), "driverName": row.driver.user.full_name, "rideBookingId": row.booking_id}


class NotificationCollectionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = Notification.objects.filter(user=request.user).order_by("-created_at")[:100]
        return ok({"items": [self.serialize(row) for row in rows], "page": 1, "pageSize": 100, "totalCount": len(rows), "totalPages": 1 if rows else 0})

    @staticmethod
    def serialize(row):
        return {"id": row.pk, "category": row.category, "title": row.title, "body": row.body, "data": row.data, "isRead": row.read_at is not None, "createdAt": row.created_at.isoformat()}


class NotificationActionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, notification_id=None, action=None):
        try:
            row = Notification.objects.get(pk=notification_id, user=request.user)
        except Notification.DoesNotExist:
            return ok({"message": "Notification not found."}, status=status.HTTP_404_NOT_FOUND)
        return ok(NotificationCollectionView.serialize(row))

    def put(self, request, notification_id=None, action=None):
        qs = Notification.objects.filter(user=request.user)
        if action == "mark-all-as-read":
            qs.filter(read_at__isnull=True).update(read_at=timezone.now())
            return ok({"updated": True})
        try:
            row = qs.get(pk=notification_id)
        except Notification.DoesNotExist:
            return ok({"message": "Notification not found."}, status=status.HTTP_404_NOT_FOUND)
        row.read_at = timezone.now()
        row.save(update_fields=["read_at"])
        return ok(NotificationCollectionView.serialize(row))

    def delete(self, request, notification_id=None):
        deleted, _ = Notification.objects.filter(pk=notification_id, user=request.user).delete()
        return ok({"deleted": deleted > 0})


class NotificationCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return ok({"count": Notification.objects.filter(user=request.user, read_at__isnull=True).count()})
