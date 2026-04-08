# booking/urls.py

from django.urls import path
from . import views

urlpatterns = [
    # ── Auth ──────────────────────────────────────────
    path('login/',         views.send_otp_view,   name='send_otp'),
    path('verify-otp/',    views.verify_otp_view, name='verify_otp'),
    path('register/',      views.register_view,   name='register'),
    path('logout/',        views.logout_view,     name='logout'),

    # ── Public ────────────────────────────────────────
    path('',               views.home_view,       name='home'),
    path('about/',         views.about_view,      name='about'),

    # ── Car Browsing ──────────────────────────────────
    path('categories/',                 views.categories_view, name='categories'),
    path('category/<int:category_id>/', views.car_list_view,   name='car_list'),
    path('car/<int:car_id>/',           views.car_detail_view, name='car_detail'),

    # ── Booking Flow ──────────────────────────────────
    path('book/<int:car_id>/type/',      views.booking_type_view,      name='booking_type'),
    path('book/<int:car_id>/details/',   views.booking_details_view,   name='booking_details'),
    path('book/<int:car_id>/documents/', views.booking_documents_view, name='booking_documents'),
    path('book/<int:car_id>/terms/',     views.booking_terms_view,     name='booking_terms'),
    path('book/<int:car_id>/payment/',   views.booking_payment_view,   name='booking_payment'),
    path('booking/<int:booking_id>/confirmation/', views.booking_confirmation_view, name='booking_confirmation'),
    # ── Cab Booking ───────────────────────────────────────
    path('cab/book/',           views.cab_booking_view,      name='cab_booking'),
    path('cab/locations/',      views.cab_locations_view,    name='cab_locations'),
    path('cab/confirmation/',   views.cab_confirmation_view, name='cab_confirmation'),
    # ── Magic Admin Link (ONE link only) ──────────────
    path('booking/verify/<str:token>/', views.admin_booking_verify_view, name='admin_booking_verify'),
    path('cab-booking/verify/<str:token>/', views.admin_cab_booking_verify_view, name='admin_cab_booking_verify'),

    # ── Magic Admin Login ─────────────────────────────
    path('admin-magic-login/',  views.admin_magic_login_view,  name='admin_magic_login'),
    path('admin-magic-logout/', views.admin_magic_logout_view, name='admin_magic_logout'),

    # ── User Dashboard ────────────────────────────────
    path('dashboard/', views.user_dashboard_view, name='user_dashboard'),

    # ── Admin Panel ───────────────────────────────────
    path('admin-panel/',                                 views.admin_dashboard_view,      name='admin_dashboard'),
    path('admin-panel/booking/<int:booking_id>/',        views.admin_booking_detail_view, name='admin_booking_detail'),
    path('admin-panel/booking/<int:booking_id>/status/', views.admin_update_status_view,  name='admin_update_status'),
    path('admin-panel/cars/',                            views.admin_car_list_view,       name='admin_car_list'),
    path('admin-panel/cars/add/',                        views.admin_car_add_view,        name='admin_car_add'),
    path('admin-panel/cars/<int:car_id>/edit/',          views.admin_car_edit_view,       name='admin_car_edit'),
    path('admin-panel/cars/<int:car_id>/delete/',        views.admin_car_delete_view,     name='admin_car_delete'),

    # ── QR Scan ───────────────────────────────────────
    path('admin-panel/scan/',                        views.admin_scan_view,        name='admin_scan'),
    path('admin-panel/scan/verify/<str:qr_token>/', views.admin_scan_verify_view, name='admin_scan_verify'),
    path('admin-panel/scan/action/<str:qr_token>/', views.admin_scan_action_view, name='admin_scan_action'),

    # ── Driver Verification (12-digit booking code) ────
    path('driver/verify/',                   views.driver_verify_booking_view,  name='driver_verify_booking'),
    path('driver/confirm/<str:booking_code>/', views.driver_confirm_ride_view,   name='driver_confirm_ride'),

    # ── API ────────────────────────────────────────────
    path('api/booking/<int:booking_id>/token/', views.api_booking_token_view, name='api_booking_token'),
    path('api/cab/calculate-distance/', views.api_calculate_distance_view, name='api_calculate_distance'),
    
    # ── Booking Cancellation ───────────────────────────
    path('booking/<int:booking_id>/cancel/', views.cancel_booking_view, name='cancel_booking'),
    path('cab-booking/<int:booking_id>/cancel/', views.cancel_cab_booking_view, name='cancel_cab_booking'),
]