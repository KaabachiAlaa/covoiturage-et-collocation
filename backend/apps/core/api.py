from drf_spectacular.types import OpenApiTypes
from rest_framework.response import Response
from rest_framework.views import APIView


class ApiView(APIView):
    serializer_class = OpenApiTypes.OBJECT


def ok(data=None, status=200, message=None):
    payload = {"success": True, "data": data}
    if message:
        payload["message"] = message
    return Response(payload, status=status)


def serialize_user(user):
    return {
        "id": str(user.pk),
        "fullName": user.full_name,
        "phoneNumber": user.phone,
        "gender": user.gender,
        "dateOfBirth": user.date_of_birth.isoformat() if user.date_of_birth else None,
        "isAdmin": user.is_superuser or user.groups.filter(name="Admin").exists(),
        "canModerate": user.is_staff or user.is_superuser or user.groups.filter(name__in=["Admin", "Moderator"]).exists(),
    }


def token_payload(user, refresh):
    return {
        "accessToken": str(refresh.access_token),
        "refreshToken": str(refresh),
        "user": serialize_user(user),
    }
