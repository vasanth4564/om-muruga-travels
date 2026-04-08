# booking/admin.py

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, OTP, CarCategory, Car, Booking, CabBooking


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display  = ('phone', 'name', 'email', 'is_admin', 'created_at')
    ordering      = ('-created_at',)
    fieldsets     = (
        (None,          {'fields': ('phone', 'password')}),
        ('Personal',    {'fields': ('name', 'email')}),
        ('Permissions', {'fields': ('is_admin', 'is_staff', 'is_active')}),
    )
    add_fieldsets = (
        (None, {'classes': ('wide',), 'fields': ('phone', 'name', 'email', 'password1', 'password2')}),
    )
    search_fields = ('phone', 'name')
    filter_horizontal = ()
    list_filter   = ('is_admin',)


@admin.register(OTP)
class OTPAdmin(admin.ModelAdmin):
    list_display = ('phone', 'otp_code', 'created_at', 'is_used')


@admin.register(CarCategory)
class CarCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'seat_type')


@admin.register(Car)
class CarAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price_per_day', 'is_available')


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display  = ('id', 'name', 'car', 'booking_type', 'from_date', 'to_date', 'status', 'payment_done')
    list_filter   = ('status', 'booking_type', 'payment_done')
    search_fields = ('name', 'phone')


@admin.register(CabBooking)
class CabBookingAdmin(admin.ModelAdmin):
    list_display  = ('id', 'name', 'pickup_location', 'dropoff_location', 'travel_date', 'distance_km', 'total_fare', 'status', 'payment_done')
    list_filter   = ('status', 'payment_done', 'travel_date')
    search_fields = ('name', 'phone', 'pickup_location', 'dropoff_location')
    readonly_fields = ('distance_km', 'total_fare', 'approve_token', 'reject_token', 'created_at', 'updated_at')