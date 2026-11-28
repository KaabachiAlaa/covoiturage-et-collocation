import os
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.core.models import (
    Booking,
    Car,
    ColocationListing,
    ColocationRequest,
    ColocationRoom,
    DriverProfile,
    Ride,
    RidePreferences,
    RoommateProfile,
    RoommateRequest,
    User,
    UserWallet,
)


class Command(BaseCommand):
    help = "Create repeatable, development-only demo accounts and marketplace data."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data is disabled when DEBUG=False.")

        password = os.getenv("DEMO_SEED_PASSWORD", "DemoOnly!2026")
        if len(password) < 8:
            raise CommandError("DEMO_SEED_PASSWORD must contain at least 8 characters.")

        today = timezone.localdate()
        accounts = [
            ("+21699999001", "Administrateur Démo", "admin"),
            ("+21699999002", "Amine Ben Salem", "driver"),
            ("+21699999003", "Sarra Trabelsi", "driver"),
            ("+21699999004", "Youssef Gharbi", "driver"),
            ("+21699999011", "Ines Mansour", "passenger"),
            ("+21699999012", "Omar Khelifi", "passenger"),
            ("+21699999013", "Meriem Haddad", "passenger"),
            ("+21699999014", "Walid Ayari", "passenger"),
        ]
        users = {}
        for phone, full_name, kind in accounts:
            user, created = User.objects.get_or_create(
                phone=phone,
                defaults={"full_name": full_name, "is_active": True},
            )
            if created:
                user.set_password(password)
                if kind == "admin":
                    user.is_staff = True
                    user.is_superuser = True
                user.save(update_fields=["password", "is_staff", "is_superuser"])
            users[kind, phone] = user

        drivers = []
        driver_phones = [phone for phone, _, kind in accounts if kind == "driver"]
        cars = [
            ("Renault Clio", "Blanche", "DEMO-001", 4),
            ("Peugeot 208", "Grise", "DEMO-002", 4),
            ("Hyundai i20", "Bleue", "DEMO-003", 5),
        ]
        for phone, car_data in zip(driver_phones, cars):
            driver_user = users["driver", phone]
            profile, _ = DriverProfile.objects.get_or_create(
                user=driver_user,
                defaults={
                    "status": DriverProfile.Status.APPROVED,
                    "license_expiry_date": today + timedelta(days=365),
                },
            )
            Car.objects.get_or_create(
                driver=profile,
                defaults={
                    "model": car_data[0],
                    "color": car_data[1],
                    "plate": car_data[2],
                    "num_of_seats": car_data[3],
                },
            )
            drivers.append(profile)

        routes = [
            ("Tunis", Decimal("36.8065"), Decimal("10.1815"), "Sousse", Decimal("35.8256"), Decimal("10.6369"), Decimal("18.00")),
            ("Tunis", Decimal("36.8065"), Decimal("10.1815"), "Hammamet", Decimal("36.4000"), Decimal("10.6167"), Decimal("12.00")),
            ("Sfax", Decimal("34.7406"), Decimal("10.7603"), "Tunis", Decimal("36.8065"), Decimal("10.1815"), Decimal("22.00")),
            ("Nabeul", Decimal("36.4513"), Decimal("10.7357"), "Sousse", Decimal("35.8256"), Decimal("10.6369"), Decimal("14.00")),
            ("Tunis", Decimal("36.8065"), Decimal("10.1815"), "Monastir", Decimal("35.7643"), Decimal("10.8113"), Decimal("20.00")),
            ("Sousse", Decimal("35.8256"), Decimal("10.6369"), "Sfax", Decimal("34.7406"), Decimal("10.7603"), Decimal("16.00")),
        ]
        rides = []
        for index, route in enumerate(routes):
            start, start_lat, start_lon, end, end_lat, end_lon, price = route
            driver = drivers[index % len(drivers)]
            departure = timezone.make_aware(
                datetime.combine(today + timedelta(days=index + 1), time(hour=8 + index % 8))
            )
            ride, _ = Ride.objects.get_or_create(
                driver=driver,
                start_address=f"{start}, Tunisie",
                end_address=f"{end}, Tunisie",
                defaults={
                    "departure_time": departure,
                    "start_latitude": start_lat,
                    "start_longitude": start_lon,
                    "end_latitude": end_lat,
                    "end_longitude": end_lon,
                    "total_seats": 3,
                    "available_seats": 3,
                    "price_per_seat": price,
                    "status": Ride.Status.SCHEDULED,
                },
            )
            RidePreferences.objects.get_or_create(
                ride=ride,
                defaults={
                    "music_allowed": index % 2 == 0,
                    "no_smoking": True,
                    "pets_welcomed": index == 3,
                    "open_to_conversation": index % 2 == 1,
                },
            )
            rides.append(ride)

        passenger_phones = [phone for phone, _, kind in accounts if kind == "passenger"]
        passengers = [users["passenger", phone] for phone in passenger_phones]
        for index, passenger in enumerate(passengers):
            ride = rides[index % len(rides)]
            Booking.objects.get_or_create(
                ride=ride,
                passenger=passenger,
                defaults={
                    "num_of_seats": 1,
                    "status": Booking.Status.PENDING,
                    "expires_at": timezone.now() + timedelta(days=1),
                },
            )
            UserWallet.objects.get_or_create(
                user=passenger,
                defaults={"balance": Decimal("100.00")},
            )

        listings = []
        listing_data = [
            ("Chambre lumineuse près du centre", "Tunis", "Centre-ville", Decimal("450.00")),
            ("Colocation calme à Sousse", "Sousse", "Khzema", Decimal("380.00")),
            ("Studio partagé proche des facultés", "Sfax", "Sakiet Ezzit", Decimal("300.00")),
            ("Chambre meublée à Hammamet", "Hammamet", "Yasmine", Decimal("520.00")),
        ]
        for index, (title, city, neighborhood, rent) in enumerate(listing_data):
            owner = passengers[index]
            listing, _ = ColocationListing.objects.get_or_create(
                owner=owner,
                title=title,
                defaults={
                    "description": "Annonce de démonstration. Contactez le propriétaire pour en savoir plus.",
                    "city": city,
                    "neighborhood": neighborhood,
                    "monthly_rent": rent,
                    "available_rooms": 1,
                    "move_in_date": today + timedelta(days=30 + index * 7),
                    "status": ColocationListing.Status.PUBLISHED,
                },
            )
            ColocationRoom.objects.get_or_create(
                listing=listing,
                title="Chambre privée",
                defaults={"description": "Chambre meublée dans une colocation conviviale.", "monthly_rent": rent},
            )
            listings.append(listing)

        for index, passenger in enumerate(passengers):
            RoommateProfile.objects.get_or_create(
                user=passenger,
                defaults={
                    "city": ("Tunis", "Sousse", "Sfax", "Tunis")[index],
                    "min_monthly_budget": Decimal("250.00") + Decimal(index * 25),
                    "max_monthly_budget": Decimal("500.00") + Decimal(index * 50),
                    "move_in_date": today + timedelta(days=30 + index * 10),
                    "bio": "Profil de démonstration à la recherche d'une colocation agréable.",
                    "lifestyle_preferences": {"smoking": False, "pets": index == 2},
                    "discoverable": True,
                },
            )

        if len(passengers) >= 2:
            RoommateRequest.objects.get_or_create(
                sender=passengers[0],
                recipient=passengers[1],
                status=RoommateRequest.Status.PENDING,
                defaults={"message": "Bonjour, votre profil de colocataire m'intéresse."},
            )
        ColocationRequest.objects.get_or_create(
            listing=listings[0],
            applicant=passengers[1],
            status=ColocationRequest.Status.PENDING,
            defaults={"room": listings[0].rooms.first(), "message": "Bonjour, la chambre est-elle toujours disponible ?"},
        )

        self.stdout.write(self.style.SUCCESS("Données de démonstration prêtes (commande réexécutable sans doublons)."))
        self.stdout.write("Comptes de démonstration (mot de passe commun configurable via DEMO_SEED_PASSWORD) :")
        for phone, full_name, kind in accounts:
            self.stdout.write(f"  {kind}: {phone} — {full_name}")
        password_hint = "DEMO_SEED_PASSWORD (valeur définie dans l'environnement)" if "DEMO_SEED_PASSWORD" in os.environ else "DemoOnly!2026"
        self.stdout.write(f"Mot de passe commun : {password_hint}")
