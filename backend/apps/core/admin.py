from django.contrib import admin
from django import forms
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import Ban, Booking, Car, ColocationListing, ColocationRequest, ColocationRoom, DriverProfile, Notification, Report, Review, Ride, RidePreferences, RoommateProfile, RoommateRequest, User, UserWallet, WalletTransaction


class AdminUserCreationForm(forms.ModelForm):
    password1 = forms.CharField(label="Password", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirm password", widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ("phone", "full_name")

    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError("Passwords do not match.")
        return password2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
            self.save_m2m()
        return user


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    add_form = AdminUserCreationForm
    ordering = ("phone",)
    list_display = ("phone", "full_name", "is_active", "is_staff")
    fieldsets = ((None, {"fields": ("phone", "password")}), ("Personal info", {"fields": ("full_name", "gender", "date_of_birth", "profile_image")}), ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}))
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("phone", "full_name", "password1", "password2")}),)
    search_fields = ("phone", "full_name")


@admin.register(Ride)
class RideAdmin(admin.ModelAdmin):
    list_display = ("id", "driver", "departure_time", "status", "available_seats")
    list_filter = ("status",)

for model in (DriverProfile, Car, RidePreferences, Booking, Notification, Review, Report, Ban, ColocationListing, ColocationRoom, ColocationRequest, RoommateProfile, RoommateRequest, UserWallet, WalletTransaction):
    admin.site.register(model)
