from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from .api import ok


class ProfileImageView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        return self.save_image(request)

    def put(self, request):
        return self.save_image(request)

    @staticmethod
    def save_image(request):
        uploaded = request.FILES.get("Image") or request.FILES.get("image")
        if uploaded is None:
            return ok({"message": "An image file is required."}, status=status.HTTP_400_BAD_REQUEST)
        if uploaded.size > 5 * 1024 * 1024:
            return ok({"message": "The image must be under 5 MB."}, status=status.HTTP_400_BAD_REQUEST)
        signature = uploaded.read(12)
        uploaded.seek(0)
        valid_signature = (
            signature.startswith(b"\xff\xd8\xff")
            or signature.startswith(b"\x89PNG\r\n\x1a\n")
            or (signature.startswith(b"RIFF") and signature[8:12] == b"WEBP")
        )
        if not valid_signature or uploaded.content_type not in {"image/jpeg", "image/png", "image/webp"}:
            return ok({"message": "Upload a valid JPEG, PNG, or WebP image."}, status=status.HTTP_400_BAD_REQUEST)
        user = request.user
        if user.profile_image:
            user.profile_image.delete(save=False)
        user.profile_image = uploaded
        user.save(update_fields=["profile_image", "updated_at"])
        return ok({"imageUrl": request.build_absolute_uri(user.profile_image.url)})
