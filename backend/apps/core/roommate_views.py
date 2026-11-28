from decimal import Decimal, InvalidOperation
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from .api import ApiView, ok
from .models import RoommateProfile, RoommateRequest


def profile_data(profile):
    return {
        "userId": str(profile.user_id), "fullName": profile.user.full_name, "city": profile.city,
        "minMonthlyBudget": str(profile.min_monthly_budget), "maxMonthlyBudget": str(profile.max_monthly_budget),
        "moveInDate": profile.move_in_date.isoformat() if profile.move_in_date else None,
        "bio": profile.bio, "lifestylePreferences": profile.lifestyle_preferences, "discoverable": profile.discoverable,
    }


class MyRoommateProfileView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            profile = RoommateProfile.objects.get(user=request.user)
        except RoommateProfile.DoesNotExist:
            return ok(None)
        return ok(profile_data(profile))

    def put(self, request):
        try:
            minimum = Decimal(str(request.data.get("minMonthlyBudget")))
            maximum = Decimal(str(request.data.get("maxMonthlyBudget")))
        except (InvalidOperation, TypeError):
            return ok({"message": "Valid minMonthlyBudget and maxMonthlyBudget values are required."}, status=status.HTTP_400_BAD_REQUEST)
        if not minimum.is_finite() or not maximum.is_finite() or minimum < 0 or maximum < minimum:
            return ok({"message": "Budget values must be finite, non-negative, and maximum must be at least minimum."}, status=status.HTTP_400_BAD_REQUEST)
        move_in = request.data.get("moveInDate") or None
        if move_in:
            move_in = parse_date(str(move_in))
            if not move_in:
                return ok({"message": "moveInDate must be an ISO date."}, status=status.HTTP_400_BAD_REQUEST)
        city = str(request.data.get("city", "")).strip()
        if not city or len(city) > 100:
            return ok({"message": "A city name of at most 100 characters is required."}, status=status.HTTP_400_BAD_REQUEST)
        preferences = request.data.get("lifestylePreferences") or {}
        if not isinstance(preferences, dict):
            return ok({"message": "lifestylePreferences must be a JSON object."}, status=status.HTTP_400_BAD_REQUEST)
        discoverable = request.data.get("discoverable", True)
        if isinstance(discoverable, str):
            discoverable = discoverable.lower() in {"true", "1", "yes"}
        profile, _ = RoommateProfile.objects.update_or_create(user=request.user, defaults={
            "city": city,
            "min_monthly_budget": minimum,
            "max_monthly_budget": maximum,
            "move_in_date": move_in,
            "bio": str(request.data.get("bio", ""))[:4000],
            "lifestyle_preferences": preferences,
            "discoverable": discoverable,
        })
        return ok(profile_data(profile))


class RoommateSearchView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = RoommateProfile.objects.filter(discoverable=True).exclude(user=request.user).select_related("user")
        params = {key.lower(): value for key, value in request.query_params.items()}
        city = params.get("city")
        if city:
            qs = qs.filter(city__iexact=city.strip())
        own = getattr(request.user, "roommate_profile", None)
        if own:
            qs = qs.filter(min_monthly_budget__lte=own.max_monthly_budget, max_monthly_budget__gte=own.min_monthly_budget)
        try:
            page = max(int(params.get("page", 1)), 1)
            size = min(max(int(params.get("pagesize", 20)), 1), 100)
        except (TypeError, ValueError):
            return ok({"message": "Page and pageSize must be integers."}, status=status.HTTP_400_BAD_REQUEST)
        total = qs.count()
        rows = list(qs.order_by("city", "user__full_name")[(page - 1) * size:page * size])
        return ok({"items": [profile_data(row) for row in rows], "page": page, "pageSize": size, "totalCount": total, "totalPages": (total + size - 1) // size})


class RoommateRequestsView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = RoommateRequest.objects.filter(sender=request.user) | RoommateRequest.objects.filter(recipient=request.user)
        rows = rows.select_related("sender", "recipient").order_by("-created_at")
        return ok([{
            "id": row.pk, "senderId": str(row.sender_id), "senderName": row.sender.full_name,
            "recipientId": str(row.recipient_id), "recipientName": row.recipient.full_name,
            "message": row.message, "status": row.status, "createdAt": row.created_at.isoformat(),
            "direction": "sent" if row.sender_id == request.user.id else "received",
        } for row in rows])

    def post(self, request):
        recipient_id = request.data.get("recipientId")
        if str(recipient_id) == str(request.user.id):
            return ok({"message": "You cannot send a roommate request to yourself."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            target = RoommateProfile.objects.select_related("user").get(user_id=recipient_id, discoverable=True)
        except RoommateProfile.DoesNotExist:
            return ok({"message": "Discoverable roommate profile not found."}, status=status.HTTP_404_NOT_FOUND)
        if RoommateRequest.objects.filter(sender=request.user, recipient=target.user, status=RoommateRequest.Status.PENDING).exists():
            return ok({"message": "A pending request already exists."}, status=status.HTTP_409_CONFLICT)
        row = RoommateRequest.objects.create(sender=request.user, recipient=target.user, message=str(request.data.get("message", ""))[:2000])
        return ok({"id": row.pk, "status": row.status}, status=status.HTTP_201_CREATED)


class RoommateRequestDecisionView(ApiView):
    permission_classes = [IsAuthenticated]

    def post(self, request, request_id, decision):
        if decision not in {"accept", "reject", "withdraw"}:
            return ok({"message": "Request action not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            row = RoommateRequest.objects.get(pk=request_id)
        except RoommateRequest.DoesNotExist:
            return ok({"message": "Request not found."}, status=status.HTTP_404_NOT_FOUND)
        if row.status != RoommateRequest.Status.PENDING:
            return ok({"message": "Only pending requests can be changed."}, status=status.HTTP_409_CONFLICT)
        if decision == "withdraw":
            if row.sender_id != request.user.id:
                return ok({"message": "Only the sender can withdraw this request."}, status=status.HTTP_403_FORBIDDEN)
            row.status = RoommateRequest.Status.WITHDRAWN
        else:
            if row.recipient_id != request.user.id:
                return ok({"message": "Only the recipient can decide this request."}, status=status.HTTP_403_FORBIDDEN)
            row.status = RoommateRequest.Status.ACCEPTED if decision == "accept" else RoommateRequest.Status.REJECTED
        updated = RoommateRequest.objects.filter(pk=row.pk, status=RoommateRequest.Status.PENDING).update(status=row.status, updated_at=timezone.now())
        if not updated:
            return ok({"message": "This request was already handled."}, status=status.HTTP_409_CONFLICT)
        return ok({"id": row.pk, "status": row.status})
