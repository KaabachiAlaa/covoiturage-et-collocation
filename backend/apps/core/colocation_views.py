from decimal import Decimal, InvalidOperation
from django.db import transaction
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from .api import ApiView, ok
from .models import ColocationListing, ColocationRequest, ColocationRoom


def room_json(room):
    return {"id": room.pk, "title": room.title, "description": room.description, "monthlyRent": str(room.monthly_rent), "isAvailable": room.is_available}


def listing_json(listing, include_rooms=True):
    result = {
        "id": listing.pk, "ownerId": str(listing.owner_id), "ownerName": listing.owner.full_name,
        "title": listing.title, "description": listing.description, "city": listing.city,
        "neighborhood": listing.neighborhood, "monthlyRent": str(listing.monthly_rent),
        "availableRooms": listing.available_rooms, "moveInDate": listing.move_in_date.isoformat() if listing.move_in_date else None,
        "status": listing.status, "createdAt": listing.created_at.isoformat(),
    }
    if include_rooms:
        result["rooms"] = [room_json(room) for room in listing.rooms.all()]
    return result


class ListingView(ApiView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsAuthenticated()]

    def get(self, request, listing_id=None):
        if listing_id is not None:
            try:
                listing = ColocationListing.objects.select_related("owner").prefetch_related("rooms").get(pk=listing_id)
            except ColocationListing.DoesNotExist:
                return ok({"message": "Listing not found."}, status=status.HTTP_404_NOT_FOUND)
            if listing.status != ColocationListing.Status.PUBLISHED and (not request.user.is_authenticated or listing.owner_id != request.user.id):
                return ok({"message": "Listing not found."}, status=status.HTTP_404_NOT_FOUND)
            return ok(listing_json(listing))
        params = {key.lower(): value for key, value in request.query_params.items()}
        mine = str(params.get("mine", "false")).lower() in {"true", "1", "yes"}
        if mine and not request.user.is_authenticated:
            return ok({"message": "Authentication is required to view your listings."}, status=status.HTTP_401_UNAUTHORIZED)
        qs = ColocationListing.objects.filter(owner=request.user) if mine else ColocationListing.objects.filter(status=ColocationListing.Status.PUBLISHED)
        qs = qs.select_related("owner").prefetch_related("rooms")
        city = params.get("city")
        minimum = params.get("minrent") or params.get("min_rent")
        maximum = params.get("maxrent") or params.get("max_rent")
        if city:
            qs = qs.filter(city__iexact=city.strip())
        if minimum:
            qs = qs.filter(monthly_rent__gte=minimum)
        if maximum:
            qs = qs.filter(monthly_rent__lte=maximum)
        qs = qs.order_by("-created_at")
        try:
            page = max(int(params.get("page", 1)), 1)
            size = min(max(int(params.get("pagesize", 20)), 1), 100)
        except (TypeError, ValueError):
            return ok({"message": "Page and pageSize must be integers."}, status=status.HTTP_400_BAD_REQUEST)
        total = qs.count()
        rows = list(qs[(page - 1) * size:page * size])
        return ok({"items": [listing_json(row) for row in rows], "page": page, "pageSize": size, "totalCount": total, "totalPages": (total + size - 1) // size})

    @transaction.atomic
    def post(self, request, listing_id=None):
        serializer = ListingInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        listing = serializer.save(owner=request.user)
        return ok(listing_json(listing), status=status.HTTP_201_CREATED)

    def patch(self, request, listing_id=None):
        try:
            listing = ColocationListing.objects.get(pk=listing_id)
        except ColocationListing.DoesNotExist:
            return ok({"message": "Listing not found."}, status=status.HTTP_404_NOT_FOUND)
        if listing.owner_id != request.user.id:
            return ok({"message": "Only the listing owner can edit it."}, status=status.HTTP_403_FORBIDDEN)
        serializer = ListingInputSerializer(listing, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        listing = serializer.save()
        return ok(listing_json(listing))

    def delete(self, request, listing_id=None):
        try:
            listing = ColocationListing.objects.get(pk=listing_id, owner=request.user)
        except ColocationListing.DoesNotExist:
            return ok({"message": "Listing not found."}, status=status.HTTP_404_NOT_FOUND)
        listing.status = ColocationListing.Status.CLOSED
        listing.save(update_fields=["status", "updated_at"])
        return ok({"id": listing.pk, "status": listing.status})


class RoomInputSerializer(serializers.ModelSerializer):
    class Meta:
        model = ColocationRoom
        fields = ["title", "description", "monthly_rent"]

    def to_internal_value(self, data):
        normalized = {"monthly_rent" if key == "monthlyRent" else key: value for key, value in data.items()}
        return super().to_internal_value(normalized)


class ListingInputSerializer(serializers.ModelSerializer):
    rooms = RoomInputSerializer(many=True, required=False, write_only=True)

    class Meta:
        model = ColocationListing
        fields = ["title", "description", "city", "neighborhood", "monthly_rent", "available_rooms", "move_in_date", "status", "rooms"]
        extra_kwargs = {"status": {"required": False}}

    def to_internal_value(self, data):
        aliases = {"monthlyRent": "monthly_rent", "availableRooms": "available_rooms", "moveInDate": "move_in_date"}
        normalized = {aliases.get(key, key): value for key, value in data.items()}
        return super().to_internal_value(normalized)

    def create(self, validated_data):
        rooms = validated_data.pop("rooms", [])
        listing = ColocationListing.objects.create(**validated_data)
        for room in rooms:
            ColocationRoom.objects.create(listing=listing, **room)
        return listing

    def update(self, instance, validated_data):
        rooms = validated_data.pop("rooms", [])
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        for room in rooms:
            ColocationRoom.objects.create(listing=instance, **room)
        return instance


class RoomView(ApiView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, listing_id):
        try:
            listing = ColocationListing.objects.select_for_update().get(pk=listing_id, owner=request.user)
        except ColocationListing.DoesNotExist:
            return ok({"message": "Owned listing not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = RoomInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        room = serializer.save(listing=listing)
        listing.available_rooms += 1
        listing.save(update_fields=["available_rooms", "updated_at"])
        return ok(room_json(room), status=status.HTTP_201_CREATED)

    @transaction.atomic
    def patch(self, request, listing_id, room_id):
        try:
            room = ColocationRoom.objects.select_for_update().get(pk=room_id, listing_id=listing_id, listing__owner=request.user)
        except ColocationRoom.DoesNotExist:
            return ok({"message": "Room not found for an owned listing."}, status=status.HTTP_404_NOT_FOUND)
        data = request.data
        if "title" in data:
            room.title = str(data["title"]).strip()
        if "description" in data:
            room.description = str(data["description"])
        rent = data.get("monthlyRent", data.get("monthly_rent"))
        if rent is not None:
            try:
                room.monthly_rent = Decimal(str(rent))
                if room.monthly_rent < 0:
                    raise InvalidOperation
            except InvalidOperation:
                return ok({"message": "monthlyRent must be a non-negative amount."}, status=status.HTTP_400_BAD_REQUEST)
        if "isAvailable" in data:
            available = str(data["isAvailable"]).lower() in {"true", "1", "yes"} if isinstance(data["isAvailable"], str) else bool(data["isAvailable"])
            if available != room.is_available:
                listing = ColocationListing.objects.select_for_update().get(pk=listing_id)
                listing.available_rooms = max(0, listing.available_rooms + (1 if available else -1))
                listing.save(update_fields=["available_rooms", "updated_at"])
                room.is_available = available
        room.save()
        return ok(room_json(room))

    @transaction.atomic
    def delete(self, request, listing_id, room_id):
        try:
            room = ColocationRoom.objects.select_for_update().get(pk=room_id, listing_id=listing_id, listing__owner=request.user)
        except ColocationRoom.DoesNotExist:
            return ok({"message": "Room not found for an owned listing."}, status=status.HTTP_404_NOT_FOUND)
        if room.is_available:
            listing = ColocationListing.objects.select_for_update().get(pk=listing_id)
            listing.available_rooms = max(0, listing.available_rooms - 1)
            listing.save(update_fields=["available_rooms", "updated_at"])
            room.is_available = False
            room.save(update_fields=["is_available"])
        return ok({"id": room.pk, "isAvailable": False})


class ColocationRequestsView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        direction = next((value for key, value in request.query_params.items() if key.lower() == "direction"), "sent")
        qs = ColocationRequest.objects.filter(listing__owner=request.user) if direction == "received" else ColocationRequest.objects.filter(applicant=request.user)
        qs = qs.select_related("listing", "listing__owner", "applicant", "room").order_by("-created_at")
        return ok([{"id": row.pk, "applicantId": str(row.applicant_id), "applicantName": row.applicant.full_name, "listing": listing_json(row.listing, False), "room": room_json(row.room) if row.room else None, "message": row.message, "status": row.status} for row in qs])

    def post(self, request):
        try:
            listing = ColocationListing.objects.get(pk=request.data.get("listingId"), status=ColocationListing.Status.PUBLISHED)
        except (ColocationListing.DoesNotExist, ValueError, TypeError):
            return ok({"message": "Published listing not found."}, status=status.HTTP_404_NOT_FOUND)
        if listing.available_rooms < 1:
            return ok({"message": "No rooms are currently available."}, status=status.HTTP_409_CONFLICT)
        if listing.owner_id == request.user.id:
            return ok({"message": "You cannot request your own listing."}, status=status.HTTP_400_BAD_REQUEST)
        room = None
        room_id = request.data.get("roomId")
        if room_id:
            try:
                room = ColocationRoom.objects.get(pk=room_id, listing=listing, is_available=True)
            except ColocationRoom.DoesNotExist:
                return ok({"message": "Available room not found for this listing."}, status=status.HTTP_404_NOT_FOUND)
        if ColocationRequest.objects.filter(listing=listing, applicant=request.user, status=ColocationRequest.Status.PENDING).exists():
            return ok({"message": "A pending request already exists."}, status=status.HTTP_409_CONFLICT)
        row = ColocationRequest.objects.create(listing=listing, room=room, applicant=request.user, message=request.data.get("message", ""))
        return ok({"id": row.pk, "status": row.status}, status=status.HTTP_201_CREATED)


class ColocationRequestDecisionView(ApiView):
    permission_classes = [IsAuthenticated]

    def post(self, request, request_id, decision):
        if decision not in {"accept", "reject", "withdraw"}:
            return ok({"message": "Request action not found."}, status=status.HTTP_404_NOT_FOUND)
        with transaction.atomic():
            try:
                row = ColocationRequest.objects.select_for_update().select_related("listing").get(pk=request_id)
            except ColocationRequest.DoesNotExist:
                return ok({"message": "Request not found."}, status=status.HTTP_404_NOT_FOUND)
            if decision == "withdraw":
                if row.applicant_id != request.user.id:
                    return ok({"message": "Only the applicant can withdraw this request."}, status=status.HTTP_403_FORBIDDEN)
                target = ColocationRequest.Status.WITHDRAWN
            else:
                if row.listing.owner_id != request.user.id:
                    return ok({"message": "Only the listing owner can decide this request."}, status=status.HTTP_403_FORBIDDEN)
                target = ColocationRequest.Status.ACCEPTED if decision == "accept" else ColocationRequest.Status.REJECTED
            if row.status != ColocationRequest.Status.PENDING:
                return ok({"message": "Only pending requests can be changed."}, status=status.HTTP_409_CONFLICT)
            listing = None
            room = None
            if target == ColocationRequest.Status.ACCEPTED:
                listing = ColocationListing.objects.select_for_update().get(pk=row.listing_id)
                if listing.available_rooms < 1:
                    return ok({"message": "No rooms are currently available."}, status=status.HTTP_409_CONFLICT)
                if row.room_id:
                    room = ColocationRoom.objects.select_for_update().get(pk=row.room_id)
                    if not room.is_available:
                        return ok({"message": "This room has already been assigned."}, status=status.HTTP_409_CONFLICT)
            row.status = target
            row.save(update_fields=["status", "updated_at"])
            if listing:
                listing.available_rooms -= 1
                listing.save(update_fields=["available_rooms", "updated_at"])
                if room:
                    room.is_available = False
                    room.save(update_fields=["is_available"])
        return ok({"id": row.pk, "status": row.status})
