from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from io import StringIO
from django.utils import timezone
from rest_framework.test import APIClient
from .models import (
    Booking,
    Car,
    ColocationListing,
    ColocationRoom,
    ColocationRequest,
    DriverProfile,
    Ride,
    RidePreferences,
    RoommateProfile,
    RoommateRequest,
    User,
    UserWallet,
)


class CarpoolApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.password = "VeryStrong!Pass902"

    def create_user(self, phone):
        return User.objects.create_user(phone=phone, password=self.password, full_name="Test Passenger")

    def authenticate(self, user):
        from rest_framework_simplejwt.tokens import RefreshToken
        token = str(RefreshToken.for_user(user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_registration_creates_account_and_returns_jwt(self):
        response = self.client.post("/api/Auth/register", {
            "fullName": "New User", "phoneNumber": "+21620000001", "password": self.password,
            "gender": 1, "dateOfBirth": "1995-01-01",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertIn("accessToken", response.data["data"])
        self.assertIn("refreshToken", response.data["data"])
        self.assertTrue(User.objects.filter(phone="+21620000001").exists())

    def test_duplicate_registration_is_rejected(self):
        self.create_user("+21620000002")
        response = self.client.post("/api/Auth/register", {
            "fullName": "Duplicate", "phoneNumber": "+21620000002", "password": self.password,
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_login_and_profile_require_valid_jwt(self):
        user = self.create_user("+21620000003")
        response = self.client.post("/api/Auth/login", {"phoneNumber": user.phone, "password": self.password}, format="json")
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['data']['accessToken']}")
        profile = self.client.get("/api/Profile")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data["data"]["phoneNumber"], user.phone)

    def test_driver_car_route_is_not_captured_by_public_driver_route(self):
        response = self.client.get("/api/Profile/driver/car")
        self.assertEqual(response.status_code, 401)

    def test_public_driver_profile_route_rejects_non_uuid_ids(self):
        response = self.client.get("/api/Profile/driver/not-a-uuid")
        self.assertEqual(response.status_code, 404)

    def test_ride_search_is_public_and_returns_pagination(self):
        response = self.client.get("/api/rides/search?page=1&pageSize=20")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["data"]["items"], [])

    def test_ride_creation_requires_authentication(self):
        response = self.client.post("/api/rides", {}, format="json")
        self.assertEqual(response.status_code, 401)

    def test_booking_reserves_and_cancellation_restores_seats(self):
        driver = self.create_user("+21620000004")
        passenger = self.create_user("+21620000005")
        profile = DriverProfile.objects.create(user=driver, status=DriverProfile.Status.APPROVED)
        ride = Ride.objects.create(
            driver=profile, start_latitude=Decimal("36.806500"), start_longitude=Decimal("10.181500"),
            start_address="Tunis", end_latitude=Decimal("35.825600"), end_longitude=Decimal("10.636990"),
            end_address="Sousse", departure_time=timezone.now() + timedelta(days=1),
            total_seats=3, available_seats=3, price_per_seat=Decimal("18.00"),
        )
        RidePreferences.objects.create(ride=ride)
        self.authenticate(passenger)
        created = self.client.post("/api/ride-bookings", {"rideId": ride.pk, "numOfSeats": 2}, format="json")
        self.assertEqual(created.status_code, 201)
        ride.refresh_from_db()
        self.assertEqual(ride.available_seats, 3)
        booking_id = created.data["data"]["bookingId"]
        self.authenticate(driver)
        accepted = self.client.post(f"/api/ride-bookings/{booking_id}/accept")
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.data["data"]["status"], 1)
        ride.refresh_from_db()
        self.assertEqual(ride.available_seats, 1)
        self.authenticate(passenger)
        cancelled = self.client.post(f"/api/ride-bookings/{booking_id}/cancel")
        self.assertEqual(cancelled.status_code, 200)
        ride.refresh_from_db()
        self.assertEqual(ride.available_seats, 3)
        self.assertEqual(Booking.objects.get(pk=booking_id).status, Booking.Status.CANCELLED)

    def test_expired_booking_cannot_be_accepted_and_does_not_reserve_seats(self):
        driver = self.create_user("+21620000010")
        passenger = self.create_user("+21620000011")
        profile = DriverProfile.objects.create(user=driver, status=DriverProfile.Status.APPROVED)
        ride = Ride.objects.create(
            driver=profile, start_latitude=Decimal("36.806500"), start_longitude=Decimal("10.181500"),
            start_address="Tunis", end_latitude=Decimal("35.825600"), end_longitude=Decimal("10.636990"),
            end_address="Sousse", departure_time=timezone.now() + timedelta(days=1),
            total_seats=2, available_seats=2, price_per_seat=Decimal("18.00"),
        )
        booking = Booking.objects.create(ride=ride, passenger=passenger, num_of_seats=1, expires_at=timezone.now() - timedelta(minutes=1))
        self.authenticate(driver)
        response = self.client.post(f"/api/ride-bookings/{booking.pk}/accept")
        self.assertEqual(response.status_code, 409)
        booking.refresh_from_db()
        ride.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.EXPIRED)
        self.assertEqual(ride.available_seats, 2)

    def test_colocation_listing_requires_auth_and_is_searchable(self):
        owner = self.create_user("+21620000006")
        self.authenticate(owner)
        created = self.client.post("/api/colocations/listings", {
            "title": "Sunny room", "description": "Near transit", "city": "Tunis",
            "monthlyRent": "500.00", "availableRooms": 1,
            "rooms": [{"title": "Bedroom", "monthlyRent": "500.00"}],
        }, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(len(created.data["data"]["rooms"]), 1)
        owned = self.client.get("/api/colocations/listings?Mine=true&Page=1&PageSize=20")
        self.assertEqual(owned.status_code, 200)
        self.assertEqual(owned.data["data"]["totalCount"], 1)
        self.client.credentials()
        found = self.client.get("/api/colocations/listings?City=Tunis&MinRent=400&MaxRent=600&Page=1&PageSize=20")
        self.assertEqual(found.status_code, 200)
        self.assertEqual(found.data["data"]["totalCount"], 1)

    def test_approved_driver_can_publish_and_public_can_find_ride(self):
        driver = self.create_user("+21620000007")
        profile = DriverProfile.objects.create(user=driver, status=DriverProfile.Status.APPROVED)
        Car.objects.create(driver=profile, model="Compact", color="Blue", plate="TEST-001", num_of_seats=4)
        self.authenticate(driver)
        departure = (timezone.now() + timedelta(minutes=5)).isoformat()
        payload = {
            "startLatitude": 36.8065, "startLongitude": 10.1815, "startAddress": "Tunis",
            "endLatitude": 35.8256, "endLongitude": 10.63699, "endAddress": "Sousse",
            "departureTime": departure, "totalSeats": 3, "pricePerSeat": 18,
            "waitingTimeMinutes": 0,
            "ridePreferences": {"musicAllowed": True, "noSmoking": True, "petsWelcomed": False, "openToConversation": True},
        }
        created = self.client.post("/api/rides", payload, format="json")
        self.assertEqual(created.status_code, 201)
        ride_id = created.data["data"]["rideId"]
        self.client.credentials()
        search = self.client.get("/api/rides/search?Criteria.StartLatitude=36.8065&Criteria.StartLongitude=10.1815&Criteria.EndLatitude=35.8256&Criteria.EndLongitude=10.63699")
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search.data["data"]["items"][0]["rideId"], ride_id)
        detail = self.client.get(f"/api/rides/{ride_id}")
        self.assertEqual(detail.status_code, 200)
        self.authenticate(driver)
        check_in = self.client.post(f"/api/rides/{ride_id}/check-in", {"latitude": 36.8065, "longitude": 10.1815}, format="json")
        self.assertEqual(check_in.status_code, 200)
        started = self.client.post(f"/api/rides/{ride_id}/start", {"latitude": 36.8065, "longitude": 10.1815}, format="json")
        self.assertEqual(started.status_code, 200)
        ended = self.client.post(f"/api/rides/{ride_id}/end", {"latitude": 35.8256, "longitude": 10.63699}, format="json")
        self.assertEqual(ended.status_code, 200)
        ride = Ride.objects.get(pk=ride_id)
        self.assertEqual(ride.status, Ride.Status.COMPLETED)

    def test_admin_driver_profile_is_approved_on_submission(self):
        admin = self.create_user("+21620000021")
        admin_group, _ = Group.objects.get_or_create(name="Admin")
        admin.groups.add(admin_group)
        self.authenticate(admin)

        response = self.client.post(
            f"/api/users/{admin.pk}/driver-profile",
            {"LicenseExpiryDate": "2030-01-01"},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["data"]["status"], DriverProfile.Status.APPROVED)
        self.assertTrue(response.data["data"]["id"])
        current_profile = self.client.get("/api/Profile").data["data"]
        self.assertTrue(current_profile["isAdmin"])
        self.assertTrue(current_profile["canModerate"])
        pending = self.client.get("/api/moderator/driver-requests/pending")
        self.assertEqual(pending.status_code, 200)

        existing_admin = self.create_user("+21620000022")
        existing_admin.groups.add(admin_group)
        DriverProfile.objects.create(user=existing_admin, status=DriverProfile.Status.PENDING)
        self.authenticate(existing_admin)
        existing_profile = self.client.get("/api/Profile/driver")
        self.assertEqual(existing_profile.data["data"]["status"], DriverProfile.Status.APPROVED)

    def test_driver_moderation_dashboard_returns_paged_details_and_uses_profile_id(self):
        admin = self.create_user("+21620000023")
        admin.is_staff = True
        admin.save(update_fields=["is_staff"])
        driver = self.create_user("+21620000024")
        profile = DriverProfile.objects.create(user=driver)
        self.authenticate(admin)

        queue = self.client.get("/api/moderator/driver-requests/pending?page=1&pageSize=10")
        self.assertEqual(queue.status_code, 200)
        self.assertEqual(queue.data["data"]["totalCount"], 1)
        self.assertEqual(queue.data["data"]["items"][0]["driverProfileId"], profile.pk)

        details = self.client.get(f"/api/moderator/driver-requests/{profile.pk}")
        self.assertEqual(details.status_code, 200)
        self.assertEqual(details.data["data"]["profileId"], profile.pk)
        self.assertEqual(details.data["data"]["fullName"], driver.full_name)

        approved = self.client.post(f"/api/moderator/driver-requests/{profile.pk}/approve")
        self.assertEqual(approved.status_code, 200)
        profile.refresh_from_db()
        self.assertEqual(profile.status, DriverProfile.Status.APPROVED)

    def test_driver_onboarding_and_admin_approval(self):
        driver = self.create_user("+21620000012")
        self.authenticate(driver)
        profile = self.client.post(f"/api/users/{driver.pk}/driver-profile", {"LicenseExpiryDate": "2030-01-01"}, format="json")
        self.assertEqual(profile.status_code, 201)
        self.assertEqual(profile.data["data"]["status"], DriverProfile.Status.PENDING)
        car = self.client.post(f"/api/users/{driver.pk}/driver-profile/car", {
            "Model": "Compact", "Color": "Blue", "Plate": "TEST-012", "NumOfSeats": 4,
        }, format="json")
        self.assertEqual(car.status_code, 201)
        admin = self.create_user("+21620000013")
        admin.is_staff = True
        admin.save(update_fields=["is_staff"])
        self.authenticate(admin)
        approved = self.client.post(f"/api/moderator/driver-requests/{driver.pk}/approve")
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.data["data"]["status"], DriverProfile.Status.APPROVED)

    def test_roommate_preferences_search_and_request_approval(self):
        seeker = self.create_user("+21620000008")
        target = self.create_user("+21620000009")
        self.authenticate(seeker)
        saved = self.client.put("/api/colocations/me/preferences", {
            "city": "Tunis", "minMonthlyBudget": "250", "maxMonthlyBudget": "600", "bio": "Quiet and tidy",
        }, format="json")
        self.assertEqual(saved.status_code, 200)
        target_client = APIClient()
        from rest_framework_simplejwt.tokens import RefreshToken
        target_token = str(RefreshToken.for_user(target).access_token)
        target_client.credentials(HTTP_AUTHORIZATION=f"Bearer {target_token}")
        target_profile = target_client.put("/api/colocations/me/preferences", {
            "city": "Tunis", "minMonthlyBudget": "300", "maxMonthlyBudget": "500", "bio": "Student",
        }, format="json")
        self.assertEqual(target_profile.status_code, 200)
        matches = self.client.get("/api/colocations/roommates?City=Tunis&Page=1&PageSize=20")
        self.assertEqual(matches.status_code, 200)
        self.assertEqual(matches.data["data"]["totalCount"], 1)
        sent = self.client.post("/api/colocations/roommate-requests", {"recipientId": str(target.pk), "message": "Want to connect?"}, format="json")
        self.assertEqual(sent.status_code, 201)
        request_id = sent.data["data"]["id"]
        accepted = target_client.post(f"/api/colocations/roommate-requests/{request_id}/accept")
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.data["data"]["status"], "accepted")
        incoming = target_client.get("/api/colocations/roommate-requests")
        self.assertEqual(incoming.data["data"][0]["direction"], "received")

    def test_report_submission_and_moderator_resolution(self):
        reporter = self.create_user("+21620000014")
        reported = self.create_user("+21620000015")
        moderator = self.create_user("+21620000016")
        moderator.groups.add(Group.objects.create(name="Moderator"))
        self.authenticate(reporter)
        created = self.client.post("/api/reports", {
            "reportedUserId": str(reported.pk), "type": "harassment", "description": "Test report",
        }, format="json")
        self.assertEqual(created.status_code, 201)
        report_id = created.data["data"]["id"]
        self.authenticate(moderator)
        queue = self.client.get("/api/reports/moderation/reports")
        self.assertEqual(queue.status_code, 200)
        self.assertEqual(queue.data["data"]["totalCount"], 1)
        summary = self.client.get("/api/reports/moderation/reports/summary")
        self.assertEqual(summary.data["data"]["pendingReportsCount"], 1)
        resolved = self.client.put(f"/api/reports/{report_id}/status", {"status": "resolved"}, format="json")
        self.assertEqual(resolved.status_code, 200)
        self.assertEqual(resolved.data["data"]["status"], "resolved")

    def test_moderator_ban_and_unban_restores_driver(self):
        driver = self.create_user("+21620000017")
        moderator = self.create_user("+21620000018")
        moderator.groups.add(Group.objects.create(name="Moderator"))
        profile = DriverProfile.objects.create(user=driver, status=DriverProfile.Status.APPROVED)
        self.authenticate(moderator)
        banned = self.client.post(f"/api/bans/{driver.pk}", {"type": "spam", "days": 3, "description": "Repeated abuse"}, format="json")
        self.assertEqual(banned.status_code, 201)
        profile.refresh_from_db()
        self.assertEqual(profile.status, DriverProfile.Status.SUSPENDED)
        ban_id = banned.data["data"]["banId"]
        current = self.client.get("/api/bans")
        self.assertEqual(current.data["data"]["totalCount"], 1)
        unbanned = self.client.patch(f"/api/bans/{ban_id}/unban")
        self.assertEqual(unbanned.status_code, 200)
        profile.refresh_from_db()
        self.assertEqual(profile.status, DriverProfile.Status.APPROVED)

    def test_admin_can_manage_roles_but_moderator_cannot(self):
        admin = self.create_user("+21620000019")
        admin.is_superuser = True
        admin.is_staff = True
        admin.save(update_fields=["is_superuser", "is_staff"])
        target = self.create_user("+21620000020")
        self.authenticate(admin)
        granted = self.client.post(f"/api/admin/users/{target.pk}/add-role/Moderator")
        self.assertEqual(granted.status_code, 200)
        self.assertTrue(target.groups.filter(name="Moderator").exists())
        users = self.client.get("/api/admin/users")
        self.assertEqual(users.status_code, 200)


class DemoSeedCommandTests(TestCase):
    @override_settings(DEBUG=True)
    def test_seed_creates_demo_marketplace_and_is_idempotent(self):
        call_command("seed_demo", stdout=StringIO())
        first_counts = (
            User.objects.filter(phone__startswith="+21699999").count(),
            DriverProfile.objects.count(),
            Car.objects.count(),
            Ride.objects.count(),
            Booking.objects.count(),
            ColocationListing.objects.count(),
            ColocationRoom.objects.count(),
            ColocationRequest.objects.count(),
            RoommateProfile.objects.count(),
            RoommateRequest.objects.count(),
            UserWallet.objects.count(),
        )

        call_command("seed_demo", stdout=StringIO())
        second_counts = (
            User.objects.filter(phone__startswith="+21699999").count(),
            DriverProfile.objects.count(),
            Car.objects.count(),
            Ride.objects.count(),
            Booking.objects.count(),
            ColocationListing.objects.count(),
            ColocationRoom.objects.count(),
            ColocationRequest.objects.count(),
            RoommateProfile.objects.count(),
            RoommateRequest.objects.count(),
            UserWallet.objects.count(),
        )

        self.assertEqual(first_counts, (8, 3, 3, 6, 4, 4, 4, 1, 4, 1, 4))
        self.assertEqual(second_counts, first_counts)
        demo_admin = User.objects.get(phone="+21699999001")
        self.assertTrue(demo_admin.is_superuser)
        self.assertTrue(demo_admin.check_password("DemoOnly!2026"))

    @override_settings(DEBUG=False)
    def test_seed_refuses_to_run_outside_debug_mode(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())
