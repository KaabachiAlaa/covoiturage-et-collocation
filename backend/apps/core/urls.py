from django.urls import path
from .auth_views import (
    ApproveDriverView, CarProfileView, ChangePasswordView, DriverProfileView, LoginView, LogoutAllView, PendingDriversView,
    LogoutView, ProfileView, PublicDriverProfileView, RefreshView, RegisterView,
)
from .media_views import ProfileImageView
from .support_views import NotificationActionView, NotificationCollectionView, NotificationCountView, ReviewsView, WalletView
from .booking_views import BookingActionView, BookingCollectionView, BookingDetailView, DriverBookingRequestsView, UserBookingsView
from .colocation_views import ColocationRequestDecisionView, ColocationRequestsView, ListingView, RoomView
from .ride_views import DriverRidesView, RideActionView, RideCollectionView, RideDetailView, RideSearchView
from .roommate_views import MyRoommateProfileView, RoommateRequestDecisionView, RoommateRequestsView, RoommateSearchView

urlpatterns = [
    path("Auth/register", RegisterView.as_view()),
    path("Auth/login", LoginView.as_view()),
    path("Auth/token/refresh", RefreshView.as_view()),
    path("Auth/logout", LogoutView.as_view()),
    path("Auth/logout/all", LogoutAllView.as_view()),
    path("Auth/password/change", ChangePasswordView.as_view()),
    path("Profile", ProfileView.as_view()),
    path("Profile/driver", DriverProfileView.as_view()),
    path("Profile/driver/<str:user_id>", PublicDriverProfileView.as_view()),
    path("Profile/driver/car", CarProfileView.as_view()),
    path("Profile/image", ProfileImageView.as_view()),
    path("Wallet", WalletView.as_view()),
    path("Notification", NotificationCollectionView.as_view()),
    path("Notification/unread-count", NotificationCountView.as_view()),
    path("Notification/mark-all-as-read", NotificationActionView.as_view(), {"action": "mark-all-as-read"}),
    path("Notification/<int:notification_id>", NotificationActionView.as_view()),
    path("Notification/<int:notification_id>/mark-as-read", NotificationActionView.as_view(), {"action": "mark-as-read"}),
    path("reviews", ReviewsView.as_view()),
    path("reviews/driver/<int:identifier>", ReviewsView.as_view(), {"target": "driver"}),
    path("reviews/ride/<int:identifier>/all", ReviewsView.as_view(), {"target": "ride"}),
    path("reviews/ride-booking/<int:identifier>", ReviewsView.as_view(), {"target": "booking"}),
    path("users/<str:user_id>/driver-profile", DriverProfileView.as_view()),
    path("users/<str:user_id>/driver-profile/car", CarProfileView.as_view()),
    path("moderator/driver-requests/pending", PendingDriversView.as_view()),
    path("moderator/driver-requests/<str:driver_id>/<str:action>", ApproveDriverView.as_view(), name="driver-review"),
    path("rides/search", RideSearchView.as_view()),
    path("rides", RideCollectionView.as_view()),
    path("rides/<int:ride_id>", RideDetailView.as_view()),
    path("rides/driver/<str:period>", DriverRidesView.as_view()),
    path("rides/<int:ride_id>/<str:action>", RideActionView.as_view()),
    path("ride-bookings", BookingCollectionView.as_view()),
    path("ride-bookings/<int:booking_id>", BookingDetailView.as_view()),
    path("ride-bookings/driver/requests", DriverBookingRequestsView.as_view()),
    path("ride-bookings/user/<str:period>", UserBookingsView.as_view()),
    path("ride-bookings/<int:booking_id>/<str:action>", BookingActionView.as_view()),
    path("colocations/listings", ListingView.as_view()),
    path("colocations/listings/<int:listing_id>", ListingView.as_view()),
    path("colocations/listings/<int:listing_id>/rooms", RoomView.as_view()),
    path("colocations/listings/<int:listing_id>/rooms/<int:room_id>", RoomView.as_view()),
    path("colocations/requests", ColocationRequestsView.as_view()),
    path("colocations/requests/<int:request_id>/<str:decision>", ColocationRequestDecisionView.as_view()),
    path("colocations/me/preferences", MyRoommateProfileView.as_view()),
    path("colocations/roommates", RoommateSearchView.as_view()),
    path("colocations/roommate-requests", RoommateRequestsView.as_view()),
    path("colocations/roommate-requests/<int:request_id>/<str:decision>", RoommateRequestDecisionView.as_view()),
]
