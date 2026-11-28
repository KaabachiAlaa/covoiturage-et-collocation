from datetime import timedelta
from django.contrib.auth.models import Group
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from .api import ApiView, ok
from .models import Ban, DriverProfile, Report, User


REASONS = {"spam": Report.Reason.SPAM, "harassment": Report.Reason.HARASSMENT, "fraud": Report.Reason.FRAUD, "other": Report.Reason.OTHER, "etc": Report.Reason.OTHER}
REPORT_STATUSES = {"pending": Report.Status.PENDING, "resolved": Report.Status.RESOLVED, "rejected": Report.Status.REJECTED}


def parse_choice(value, choices):
    if isinstance(value, int):
        values = list(choices.values())
        return values[value] if 0 <= value < len(values) else None
    normalized = str(value or "").strip().lower()
    return choices.get(normalized)


def is_moderator(user):
    return user.is_superuser or user.groups.filter(name__in=["Admin", "Moderator"]).exists()


def is_admin(user):
    return user.is_superuser or user.groups.filter(name="Admin").exists()


def report_data(report):
    return {
        "id": report.pk,
        "reporterUserId": str(report.reporter_id),
        "reporterName": report.reporter.full_name,
        "reportedUserId": str(report.reported_user_id),
        "reportedUserName": report.reported_user.full_name,
        "type": report.reason,
        "status": report.status,
        "description": report.description,
        "createdAt": report.created_at.isoformat(),
        "updatedAt": report.updated_at.isoformat() if report.updated_at else None,
    }


def page_data(queryset, serializer, request):
    try:
        page = max(int(request.query_params.get("Page", request.query_params.get("page", 1))), 1)
        page_size = min(max(int(request.query_params.get("PageSize", request.query_params.get("pageSize", 20))), 1), 100)
    except (TypeError, ValueError):
        page, page_size = 1, 20
    total = queryset.count()
    rows = queryset[(page - 1) * page_size:page * page_size]
    return {"items": [serializer(row) for row in rows], "page": page, "pageSize": page_size, "totalCount": total, "totalPages": (total + page_size - 1) // page_size}


class ReportsCollectionView(ApiView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        reported_user_id = request.data.get("reportedUserId")
        reason = parse_choice(request.data.get("type"), REASONS)
        description = str(request.data.get("description") or "").strip()
        if not reported_user_id or not reason:
            return ok({"message": "reportedUserId and a valid report type are required."}, status=status.HTTP_400_BAD_REQUEST)
        if len(description) > 1000:
            return ok({"message": "Description must be 1000 characters or fewer."}, status=status.HTTP_400_BAD_REQUEST)
        if str(reported_user_id) == str(request.user.id):
            return ok({"message": "You cannot report your own account."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            target = User.objects.get(pk=reported_user_id, is_active=True, is_deleted=False)
        except (User.DoesNotExist, ValueError, TypeError):
            return ok({"message": "Reported user not found."}, status=status.HTTP_404_NOT_FOUND)
        report = Report.objects.create(reporter=request.user, reported_user=target, reason=reason, description=description)
        return ok({"id": report.pk, "status": report.status}, status=status.HTTP_201_CREATED)


class ReportDetailView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request, report_id):
        try:
            report = Report.objects.select_related("reporter", "reported_user").get(pk=report_id)
        except Report.DoesNotExist:
            return ok({"message": "Report not found."}, status=status.HTTP_404_NOT_FOUND)
        if not is_moderator(request.user) and request.user.id not in {report.reporter_id, report.reported_user_id}:
            return ok({"message": "You cannot view this report."}, status=status.HTTP_403_FORBIDDEN)
        return ok(report_data(report))


class ModerationReportsView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_moderator(request.user):
            return ok({"message": "Moderator access is required."}, status=status.HTTP_403_FORBIDDEN)
        queryset = Report.objects.select_related("reporter", "reported_user").order_by("-created_at")
        reason = parse_choice(request.query_params.get("Reason", request.query_params.get("reason")), REASONS)
        report_status = parse_choice(request.query_params.get("Status", request.query_params.get("status")), REPORT_STATUSES)
        reported_user_id = request.query_params.get("ReportedUserId", request.query_params.get("reportedUserId"))
        if reason:
            queryset = queryset.filter(reason=reason)
        if report_status:
            queryset = queryset.filter(status=report_status)
        if reported_user_id:
            queryset = queryset.filter(reported_user_id=reported_user_id)
        return ok(page_data(queryset, report_data, request))


class ModerationSummaryView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_moderator(request.user):
            return ok({"message": "Moderator access is required."}, status=status.HTTP_403_FORBIDDEN)
        today = timezone.localdate()
        return ok({
            "pendingReportsCount": Report.objects.filter(status=Report.Status.PENDING).count(),
            "reportsTodayCount": Report.objects.filter(created_at__date=today).count(),
            "reportedUsersCount": Report.objects.values("reported_user_id").distinct().count(),
        })


class ReportedUserReportsView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request, reported_user_id):
        if not is_moderator(request.user):
            return ok({"message": "Moderator access is required."}, status=status.HTTP_403_FORBIDDEN)
        try:
            target = User.objects.get(pk=reported_user_id)
        except (User.DoesNotExist, ValueError):
            return ok({"message": "Reported user not found."}, status=status.HTTP_404_NOT_FOUND)
        queryset = Report.objects.filter(reported_user=target).select_related("reporter", "reported_user").order_by("-created_at")
        result = page_data(queryset, report_data, request)
        return ok({"reportedUserId": str(target.pk), "reportedUserName": target.full_name, "reports": result})


class ReportStatusView(ApiView):
    permission_classes = [IsAuthenticated]

    def put(self, request, report_id):
        if not is_moderator(request.user):
            return ok({"message": "Moderator access is required."}, status=status.HTTP_403_FORBIDDEN)
        new_status = parse_choice(request.data.get("status"), REPORT_STATUSES)
        if not new_status:
            return ok({"message": "status must be pending, resolved, or rejected."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            report = Report.objects.get(pk=report_id)
        except Report.DoesNotExist:
            return ok({"message": "Report not found."}, status=status.HTTP_404_NOT_FOUND)
        report.status = new_status
        report.updated_at = timezone.now()
        report.save(update_fields=["status", "updated_at"])
        return ok({"id": report.pk, "status": report.status})


def ban_data(ban):
    return {
        "banId": ban.pk,
        "driverProfileId": ban.driver_profile_id,
        "driverUserId": str(ban.driver_profile.user_id),
        "name": ban.driver_profile.user.full_name,
        "type": ban.reason,
        "expirationDate": ban.banned_until.isoformat() if ban.banned_until else None,
        "moderatorName": ban.banned_by.full_name,
        "description": ban.description,
        "isActive": ban.is_active,
    }


class BanCollectionView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_moderator(request.user):
            return ok({"message": "Moderator access is required."}, status=status.HTTP_403_FORBIDDEN)
        now = timezone.now()
        queryset = Ban.objects.filter(banned_from__lte=now).filter(Q(banned_until__isnull=True) | Q(banned_until__gt=now)).select_related("driver_profile__user", "banned_by").order_by("-created_at")
        return ok(page_data(queryset, ban_data, request))


class BanCreateView(ApiView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, driver_user_id):
        if not is_moderator(request.user):
            return ok({"message": "Moderator access is required."}, status=status.HTTP_403_FORBIDDEN)
        reason = parse_choice(request.data.get("type"), REASONS)
        try:
            days = int(request.data.get("days"))
        except (TypeError, ValueError):
            days = 0
        description = str(request.data.get("description") or "").strip()
        if not reason or days <= 0 or len(description) > 1000:
            return ok({"message": "A valid type, positive days, and description of at most 1000 characters are required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            profile = DriverProfile.objects.select_for_update().select_related("user").get(user_id=driver_user_id)
        except (DriverProfile.DoesNotExist, ValueError):
            return ok({"message": "Driver profile not found."}, status=status.HTTP_404_NOT_FOUND)
        now = timezone.now()
        active_ban = Ban.objects.filter(driver_profile=profile, banned_from__lte=now).filter(Q(banned_until__isnull=True) | Q(banned_until__gt=now)).exists()
        if active_ban:
            return ok({"message": "This driver already has an active ban."}, status=status.HTTP_409_CONFLICT)
        ban = Ban.objects.create(
            driver_profile=profile, banned_by=request.user, reason=reason,
            banned_from=now, banned_until=now + timedelta(days=days),
            previous_driver_status=profile.status, description=description,
        )
        profile.status = DriverProfile.Status.SUSPENDED
        profile.save(update_fields=["status", "updated_at"])
        return ok(ban_data(ban), status=status.HTTP_201_CREATED)


class BanSummaryView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_moderator(request.user):
            return ok({"message": "Moderator access is required."}, status=status.HTTP_403_FORBIDDEN)
        now = timezone.now()
        active = Ban.objects.filter(banned_from__lte=now).filter(Q(banned_until__isnull=True) | Q(banned_until__gt=now))
        total = active.count()
        stats = active.values("reason").annotate(count=Count("id")).order_by("reason")
        return ok({"totalBannedUsersCount": total, "statistics": [
            {"type": row["reason"], "count": row["count"], "percentage": round(row["count"] * 100 / total, 2) if total else 0}
            for row in stats
        ]})


class BanUnbanView(ApiView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, ban_id):
        if not is_moderator(request.user):
            return ok({"message": "Moderator access is required."}, status=status.HTTP_403_FORBIDDEN)
        try:
            ban = Ban.objects.select_for_update().select_related("driver_profile").get(pk=ban_id)
        except Ban.DoesNotExist:
            return ok({"message": "Ban not found."}, status=status.HTTP_404_NOT_FOUND)
        if not ban.is_active:
            return ok({"message": "This ban is already inactive."}, status=status.HTTP_409_CONFLICT)
        now = timezone.now()
        ban.banned_until = now
        ban.updated_at = now
        ban.save(update_fields=["banned_until", "updated_at"])
        profile = ban.driver_profile
        another_active = Ban.objects.filter(driver_profile=profile, banned_from__lte=now).filter(Q(banned_until__isnull=True) | Q(banned_until__gt=now)).exists()
        if not another_active and profile.status == DriverProfile.Status.SUSPENDED:
            profile.status = ban.previous_driver_status or DriverProfile.Status.APPROVED
            profile.save(update_fields=["status", "updated_at"])
        return ok({"banId": ban.pk, "isActive": False})


class BanHistoryView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            profile = DriverProfile.objects.get(user=request.user)
        except DriverProfile.DoesNotExist:
            return ok({"driverProfileId": None, "totalBannedDays": 0, "latestBannedUntil": None, "history": []})
        rows = list(Ban.objects.filter(driver_profile=profile).order_by("-banned_from"))
        total_days = sum(max((min(row.banned_until or timezone.now(), timezone.now()) - row.banned_from).days, 0) for row in rows)
        latest_until = rows[0].banned_until if rows else None
        return ok({
            "driverProfileId": profile.pk,
            "totalBannedDays": total_days,
            "latestBannedUntil": latest_until.isoformat() if latest_until else None,
            "history": [{"from": row.banned_from.isoformat(), "until": row.banned_until.isoformat() if row.banned_until else None, "type": row.reason, "description": row.description, "durationDays": max(((row.banned_until or timezone.now()) - row.banned_from).days, 0)} for row in rows],
        })


class AdminUsersView(ApiView):
    permission_classes = [IsAuthenticated]

    def get(self, request, user_id=None):
        if not is_admin(request.user):
            return ok({"message": "Administrator access is required."}, status=status.HTTP_403_FORBIDDEN)
        if user_id:
            try:
                user = User.objects.get(pk=user_id)
            except (User.DoesNotExist, ValueError):
                return ok({"message": "User not found."}, status=status.HTTP_404_NOT_FOUND)
            return ok(self.serialize(user))
        queryset = User.objects.filter(is_deleted=False).order_by("-created_at")
        search = request.query_params.get("search")
        if search:
            queryset = queryset.filter(Q(full_name__icontains=search) | Q(phone__icontains=search))
        return ok(page_data(queryset, self.serialize, request))

    @staticmethod
    def serialize(user):
        driver_profile = getattr(user, "driver_profile", None)
        return {"id": str(user.pk), "fullName": user.full_name, "phoneNumber": user.phone, "roles": list(user.groups.values_list("name", flat=True)), "isAdmin": user.is_superuser, "isDriver": driver_profile is not None, "driverStatus": driver_profile.status if driver_profile else None, "createdAt": user.created_at.isoformat()}


class AdminRoleView(ApiView):
    permission_classes = [IsAuthenticated]

    def post(self, request, user_id, role):
        return self.update_role(request, user_id, role, adding=True)

    def delete(self, request, user_id, role):
        return self.update_role(request, user_id, role, adding=False)

    def update_role(self, request, user_id, role, adding):
        if not is_admin(request.user):
            return ok({"message": "Administrator access is required."}, status=status.HTTP_403_FORBIDDEN)
        role = role.strip().title()
        if role not in {"Admin", "Moderator", "User"}:
            return ok({"message": "Unknown role."}, status=status.HTTP_404_NOT_FOUND)
        if adding and role == "Admin" and not request.user.is_superuser:
            return ok({"message": "Only a superuser can grant the Admin role."}, status=status.HTTP_403_FORBIDDEN)
        try:
            user = User.objects.get(pk=user_id)
        except (User.DoesNotExist, ValueError):
            return ok({"message": "User not found."}, status=status.HTTP_404_NOT_FOUND)
        group, _ = Group.objects.get_or_create(name=role)
        if adding:
            user.groups.add(group)
        else:
            user.groups.remove(group)
        if role in {"Admin", "Moderator"} and adding:
            user.is_staff = True
        elif not user.is_superuser:
            user.is_staff = user.groups.filter(name__in=["Admin", "Moderator"]).exists()
        user.save(update_fields=["is_staff"])
        return ok({"userId": str(user.pk), "roles": list(user.groups.values_list("name", flat=True))})
