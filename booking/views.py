# booking/views.py

import random
import datetime
import urllib.parse
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.conf import settings
from django.db.models import Q
from django.http import JsonResponse

from .models import User, OTP, Car, CarCategory, Booking, CabBooking
from .forms import (PhoneForm, OTPForm, RegisterForm,
                    BookingDetailsForm, DocumentUploadForm, TermsForm,
                    CarForm, CarCategoryForm, CabBookingForm, CabBookingConfirmationForm)
from .utils import generate_token


def is_magic_admin(request):
    """Check if admin verified via magic login"""
    return request.session.get('admin_magic_verified', False)


# ─── Helpers ─────────────────────────────────────────────────────────────────

def generate_otp():
    """Generate a 6-digit OTP"""
    return str(random.randint(100000, 999999))


def is_car_available(car, from_date, to_date, exclude_booking_id=None):
    """Check if car is free for the given date range"""
    qs = Booking.objects.filter(
        car=car,
        status__in=['pending', 'approved'],
        payment_done=True,
    ).filter(
        Q(from_date__lte=to_date) & Q(to_date__gte=from_date)
    )
    if exclude_booking_id:
        qs = qs.exclude(id=exclude_booking_id)
    return not qs.exists()


def admin_required(view_func):
    """Decorator: only allow admin users"""
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_admin:
            messages.error(request, "Admin access required.")
            return redirect('home')
        return view_func(request, *args, **kwargs)
    return wrapper


# ─── Auth Views ──────────────────────────────────────────────────────────────

def send_otp_view(request):
    """Enter phone → generate & show OTP"""
    if request.user.is_authenticated:
        return redirect('home')

    form = PhoneForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        phone = form.cleaned_data['phone']

        # Generate OTP and save
        otp_code = generate_otp()
        OTP.objects.create(phone=phone, otp_code=otp_code)

        # Store phone in session
        request.session['otp_phone'] = phone

        # In production, send via SMS API. For now, show in message.
        messages.info(request, f"📱 Your OTP is: {otp_code}  (Simulated — no real SMS sent)")
        return redirect('verify_otp')

    return render(request, 'auth/send_otp.html', {'form': form})


def verify_otp_view(request):
    """Verify OTP entered by user"""
    phone = request.session.get('otp_phone')
    if not phone:
        return redirect('send_otp')

    form = OTPForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        entered_otp = form.cleaned_data['otp']
        expiry_time = timezone.now() - datetime.timedelta(minutes=settings.OTP_EXPIRY_MINUTES)

        otp_obj = OTP.objects.filter(
            phone=phone,
            otp_code=entered_otp,
            is_used=False,
            created_at__gte=expiry_time
        ).last()

        if otp_obj:
            otp_obj.is_used = True
            otp_obj.save()

            # Get or create user
            user = User.objects.filter(phone=phone).first()
            if not user:
                request.session['new_user_phone'] = phone
                return redirect('register')

            login(request, user)
            messages.success(request, f"Welcome back, {user.name}! 🎉")
            return redirect(request.session.pop('next_url', 'home'))
        else:
            messages.error(request, "Invalid or expired OTP. Please try again.")

    return render(request, 'auth/verify_otp.html', {'form': form, 'phone': phone})


def register_view(request):
    """Register new user after OTP verified"""
    phone = request.session.get('new_user_phone')
    if not phone:
        return redirect('send_otp')

    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = User.objects.create_user(
            phone=phone,
            name=form.cleaned_data['name'],
            email=form.cleaned_data.get('email', '')
        )
        login(request, user)
        request.session.pop('new_user_phone', None)
        messages.success(request, f"Welcome to Om Muruga Travels, {user.name}! 🚗")
        return redirect('home')

    return render(request, 'auth/register.html', {'form': form, 'phone': phone})


def logout_view(request):
    """Logout user and redirect to home"""
    if request.method == 'POST':
        logout(request)
        messages.success(request, "Logged out successfully.")
        return redirect('home')
    # Allow GET for backward compatibility
    logout(request)
    messages.success(request, "Logged out successfully.")
    return redirect('home')


# ─── Booking Cancellation ─────────────────────────────────────────────────────

@login_required
def cancel_booking_view(request, booking_id):
    """
    Cancel a car booking - POST request with CSRF token
    Returns JSON response for AJAX handling
    
    ✓ VERIFIED: Filters by logged-in user
    ✓ VERIFIED: Updates status to lowercase 'cancelled'
    ✓ VERIFIED: Returns correct JSON response
    ✓ VERIFIED: Prevents duplicate cancellation
    """
    # Only accept POST
    if request.method != 'POST':
        return JsonResponse({
            'success': False, 
            'message': 'Method not allowed - only POST accepted'
        }, status=405)
    
    try:
        # CRITICAL: Filter by ID AND logged-in user
        booking = get_object_or_404(Booking, id=booking_id, user=request.user)
        
        print(f"[CANCEL DEBUG] Booking found: ID={booking.id}, Current Status={booking.status}, User={request.user.phone}")
        
        # Check if already cancelled (prevent duplicate)
        if booking.status == 'cancelled':
            print(f"[CANCEL DEBUG] Booking already cancelled")
            return JsonResponse({
                'success': False, 
                'message': 'This booking is already cancelled',
                'current_status': booking.status
            }, status=400)
        
        # Prevent cancellation of certain statuses
        non_cancellable_statuses = ['taken', 'returned']
        if booking.status in non_cancellable_statuses:
            print(f"[CANCEL DEBUG] Cannot cancel - status is {booking.status}")
            return JsonResponse({
                'success': False,
                'message': f'Cannot cancel a booking with status: {booking.get_status_display()}'
            }, status=400)
        
        # Update status to lowercase 'cancelled' (database value)
        booking.status = 'cancelled'
        booking.save(update_fields=['status', 'updated_at'])
        
        # Verify update
        booking.refresh_from_db()
        print(f"[CANCEL DEBUG] Status updated and verified. New status: {booking.status}")
        
        return JsonResponse({
            'success': True,
            'message': 'Booking cancelled successfully',
            'booking_id': booking.id,
            'new_status': booking.status  # Return lowercase value
        }, status=200)  # Explicitly return 200
    
    except Booking.DoesNotExist:
        print(f"[CANCEL DEBUG] Booking not found or unauthorized")
        return JsonResponse({
            'success': False, 
            'message': 'Booking not found or you do not have permission'
        }, status=404)
    
    except Exception as e:
        print(f"[CANCEL DEBUG] Exception: {str(e)}")
        import traceback
        traceback.print_exc()
        return JsonResponse({
            'success': False, 
            'message': f'Server error: {str(e)}'
        }, status=500)


@login_required
def cancel_cab_booking_view(request, booking_id):
    """
    Cancel a cab booking - POST request with CSRF token
    Returns JSON response for AJAX handling
    
    ✓ VERIFIED: Filters by logged-in user
    ✓ VERIFIED: Updates status to lowercase 'cancelled'
    ✓ VERIFIED: Returns correct JSON response
    ✓ VERIFIED: Prevents duplicate cancellation
    """
    # Only accept POST
    if request.method != 'POST':
        return JsonResponse({
            'success': False, 
            'message': 'Method not allowed - only POST accepted'
        }, status=405)
    
    try:
        # CRITICAL: Filter by ID AND logged-in user
        booking = get_object_or_404(CabBooking, id=booking_id, user=request.user)
        
        print(f"[CANCEL DEBUG] Cab booking found: ID={booking.id}, Current Status={booking.status}, User={request.user.phone}")
        
        # Check if already cancelled (prevent duplicate)
        if booking.status == 'cancelled':
            print(f"[CANCEL DEBUG] Cab booking already cancelled")
            return JsonResponse({
                'success': False, 
                'message': 'This booking is already cancelled',
                'current_status': booking.status
            }, status=400)
        
        # Prevent cancellation of certain statuses
        non_cancellable_statuses = ['verified', 'completed']
        if booking.status in non_cancellable_statuses:
            print(f"[CANCEL DEBUG] Cannot cancel - status is {booking.status}")
            return JsonResponse({
                'success': False,
                'message': f'Cannot cancel a booking with status: {booking.get_status_display()}'
            }, status=400)
        
        # Update status to lowercase 'cancelled' (database value)
        booking.status = 'cancelled'
        booking.save(update_fields=['status', 'updated_at'])
        
        # Verify update
        booking.refresh_from_db()
        print(f"[CANCEL DEBUG] Cab booking status updated and verified. New status: {booking.status}")
        
        return JsonResponse({
            'success': True,
            'message': 'Booking cancelled successfully',
            'booking_id': booking.id,
            'new_status': booking.status  # Return lowercase value
        }, status=200)  # Explicitly return 200
    
    except CabBooking.DoesNotExist:
        print(f"[CANCEL DEBUG] Cab booking not found or unauthorized")
        return JsonResponse({
            'success': False, 
            'message': 'Booking not found or you do not have permission'
        }, status=404)
    
    except Exception as e:
        print(f"[CANCEL DEBUG] Exception: {str(e)}")
        import traceback
        traceback.print_exc()
        return JsonResponse({
            'success': False, 
            'message': f'Server error: {str(e)}'
        }, status=500)


# ─── Public Pages ─────────────────────────────────────────────────────────────

def home_view(request):
    categories = CarCategory.objects.prefetch_related('cars').all()
    return render(request, 'home.html', {'categories': categories})


def about_view(request):
    return render(request, 'about.html')


# ─── Car Browsing ─────────────────────────────────────────────────────────────

def categories_view(request):
    """Show 5-seater and 7-seater categories"""
    if not request.user.is_authenticated:
        request.session['next_url'] = '/categories/'
        messages.warning(request, "Please log in to browse and book cars.")
        return redirect('send_otp')

    categories = CarCategory.objects.prefetch_related('cars').all()
    return render(request, 'cars/categories.html', {'categories': categories})


def car_list_view(request, category_id):
    """List cars in a category"""
    category = get_object_or_404(CarCategory, id=category_id)
    cars = Car.objects.filter(category=category, is_available=True)
    return render(request, 'cars/car_list.html', {'category': category, 'cars': cars})


def car_detail_view(request, car_id):
    """Car detail page with Book Now button"""
    car = get_object_or_404(Car, id=car_id)
    return render(request, 'cars/car_detail.html', {'car': car})


# ─── Booking Flow ─────────────────────────────────────────────────────────────

@login_required
def booking_type_view(request, car_id):
    """Step 1: Redirect to booking details (self-driving only)"""
    car  = get_object_or_404(Car, id=car_id)
    # Automatically set booking type to self_driving
    request.session['booking_type'] = 'self_driving'
    request.session['booking_car_id'] = car_id
    return redirect('booking_details', car_id=car_id)


@login_required
def booking_details_view(request, car_id):
    """Step 2: Fill booking details"""
    car = get_object_or_404(Car, id=car_id)
    if 'booking_type' not in request.session:
        return redirect('booking_type', car_id=car_id)

    form = BookingDetailsForm(request.POST or None, initial={
        'name': request.user.name,
        'phone': request.user.phone,
        'email': request.user.email,
    })

    if request.method == 'POST' and form.is_valid():
        from_date = form.cleaned_data['from_date']
        to_date   = form.cleaned_data['to_date']

        # Availability check
        if not is_car_available(car, from_date, to_date):
            messages.error(request, f"Sorry, {car.name} is not available for the selected dates.")
            return render(request, 'booking/step2_details.html', {'form': form, 'car': car})

        # Store in session
        request.session['booking_details'] = {
            'name': form.cleaned_data['name'],
            'phone': form.cleaned_data['phone'],
            'alt_phone': form.cleaned_data.get('alt_phone', ''),
            'email': form.cleaned_data.get('email', ''),
            'location': form.cleaned_data['location'],
            'from_date': str(from_date),
            'to_date': str(to_date),
        }
        return redirect('booking_documents', car_id=car_id)

    return render(request, 'booking/step2_details.html', {'form': form, 'car': car})


@login_required
def booking_documents_view(request, car_id):
    """Step 3: Upload Aadhar & License"""
    car = get_object_or_404(Car, id=car_id)
    if 'booking_details' not in request.session:
        return redirect('booking_details', car_id=car_id)

    form = DocumentUploadForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        request.session['booking_docs_ready'] = True
        # Temporarily store files in session via flag; actual save happens at payment
        request.session['aadhar_filename']  = request.FILES['aadhar_image'].name
        request.session['license_filename'] = request.FILES['license_image'].name
        # Save files temporarily
        request.session['temp_car_id'] = car_id
        # Store files in a temp location identified by session key
        from django.core.files.storage import default_storage
        sid = request.session.session_key
        default_storage.save(f'temp/{sid}_aadhar',  request.FILES['aadhar_image'])
        default_storage.save(f'temp/{sid}_license', request.FILES['license_image'])
        return redirect('booking_terms', car_id=car_id)

    return render(request, 'booking/step3_documents.html', {'form': form, 'car': car})


@login_required
def booking_terms_view(request, car_id):
    """Step 4: Accept Terms & Conditions"""
    car = get_object_or_404(Car, id=car_id)
    if not request.session.get('booking_docs_ready'):
        return redirect('booking_documents', car_id=car_id)

    form = TermsForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        request.session['terms_accepted'] = True
        return redirect('booking_payment', car_id=car_id)

    return render(request, 'booking/step4_terms.html', {'form': form, 'car': car})


@login_required
def booking_payment_view(request, car_id):
    """Step 5: Pay ₹100 advance — generates tokens after payment"""
    car = get_object_or_404(Car, id=car_id)
    if not request.session.get('terms_accepted'):
        return redirect('booking_terms', car_id=car_id)

    if request.method == 'POST':
        from .utils import generate_token, build_admin_whatsapp_message
        details      = request.session.get('booking_details', {})
        booking_type = request.session.get('booking_type', 'rental')

        # Retrieve temp uploaded files
        from django.core.files.storage import default_storage
        from django.core.files.base import ContentFile
        sid = request.session.session_key

        aadhar_content  = default_storage.open(f'temp/{sid}_aadhar').read()
        license_content = default_storage.open(f'temp/{sid}_license').read()
        aadhar_name     = request.session.get('aadhar_filename', 'aadhar.jpg')
        license_name    = request.session.get('license_filename', 'license.jpg')

        # Create booking with unique tokens
        booking = Booking(
            user=request.user,
            car=car,
            booking_type=booking_type,
            name=details['name'],
            phone=details['phone'],
            alt_phone=details.get('alt_phone', ''),
            email=details.get('email', ''),
            location=details['location'],
            from_date=details['from_date'],
            to_date=details['to_date'],
            payment_done=True,
            status='pending',
            approve_token=generate_token(),
            reject_token=generate_token(),
            qr_token=generate_token(),
        )
        booking.aadhar_image.save(aadhar_name,   ContentFile(aadhar_content))
        booking.license_image.save(license_name, ContentFile(license_content))
        booking.save()

        # Cleanup temp files
        default_storage.delete(f'temp/{sid}_aadhar')
        default_storage.delete(f'temp/{sid}_license')

        # Clear session
        for key in ['booking_type', 'booking_car_id', 'booking_details',
                    'booking_docs_ready', 'terms_accepted',
                    'aadhar_filename', 'license_filename', 'temp_car_id']:
            request.session.pop(key, None)

        # Build admin WhatsApp message with approve/reject links
        admin_number = settings.WHATSAPP_ADMIN_NUMBER
        wa_message   = build_admin_whatsapp_message(booking, request)
        whatsapp_url = f"https://wa.me/{admin_number}?text={urllib.parse.quote(wa_message)}"

        messages.success(request, "🎉 Payment successful! Your booking is confirmed.")
        return redirect('booking_confirmation', booking_id=booking.id)

    return render(request, 'booking/payment.html', {'car': car})


@login_required
def booking_confirmation_view(request, booking_id):
    """Booking confirmed — show WhatsApp button to notify admin"""
    booking      = get_object_or_404(Booking, id=booking_id, user=request.user)
    admin_number = settings.WHATSAPP_ADMIN_NUMBER

    from .utils import build_admin_whatsapp_message
    wa_message   = build_admin_whatsapp_message(booking, request)
    whatsapp_url = f"https://wa.me/{admin_number}?text={urllib.parse.quote(wa_message)}"

    return render(request, 'booking/confirmation.html', {
        'booking': booking,
        'whatsapp_url': whatsapp_url,
    })


# ─── Cab Booking Flow ─────────────────────────────────────────────────────────

@login_required
def cab_booking_view(request):
    """Cab booking form - collect passenger details"""
    form = CabBookingForm(request.POST or None)
    
    if request.method == 'POST' and form.is_valid():
        # Store details in session
        request.session['cab_details'] = {
            'name': form.cleaned_data['name'],
            'phone': form.cleaned_data['phone'],
            'alt_phone': form.cleaned_data.get('alt_phone', ''),
            'email': form.cleaned_data.get('email', ''),
            'travel_date': str(form.cleaned_data['travel_date']),
        }
        return redirect('cab_locations')
    
    return render(request, 'booking/cab_booking.html', {'form': form})


@login_required
def cab_locations_view(request):
    """Map-based location picker for pickup and dropoff using Leaflet and OpenStreetMap"""
    details = request.session.get('cab_details')
    if not details:
        return redirect('cab_booking')
    
    return render(request, 'booking/cab_locations.html', {
        'details': details,
    })


@login_required
def cab_confirmation_view(request):
    """Show fare calculation and confirm booking"""
    details = request.session.get('cab_details')
    if not details:
        return redirect('cab_booking')
    
    # Get location details from session or POST
    pickup_location = request.session.get('pickup_location')
    dropoff_location = request.session.get('dropoff_location')
    pickup_lat = request.session.get('pickup_lat')
    pickup_lng = request.session.get('pickup_lng')
    dropoff_lat = request.session.get('dropoff_lat')
    dropoff_lng = request.session.get('dropoff_lng')
    distance_km = request.session.get('distance_km')
    
    if not all([pickup_location, dropoff_location, distance_km]):
        return redirect('cab_locations')
    
    # Calculate fare
    distance_km = float(distance_km)
    fare_per_km = 13.00
    total_fare = distance_km * fare_per_km
    
    if request.method == 'POST':
        form = CabBookingConfirmationForm(request.POST)
        if form.is_valid():
            # Generate map URLs
            pickup_map_url = f"https://maps.google.com/?q={pickup_lat},{pickup_lng}"
            dropoff_map_url = f"https://maps.google.com/?q={dropoff_lat},{dropoff_lng}"
            
            # Create cab booking
            cab_booking = CabBooking(
                user=request.user,
                name=details['name'],
                phone=details['phone'],
                alt_phone=details.get('alt_phone', ''),
                email=details.get('email', ''),
                pickup_location=pickup_location,
                pickup_lat=pickup_lat,
                pickup_lng=pickup_lng,
                pickup_map_url=pickup_map_url,
                dropoff_location=dropoff_location,
                dropoff_lat=dropoff_lat,
                dropoff_lng=dropoff_lng,
                dropoff_map_url=dropoff_map_url,
                travel_date=details['travel_date'],
                distance_km=distance_km,
                total_fare=total_fare,
                payment_done=True,
                status='pending',
                approve_token=generate_token(),
                reject_token=generate_token(),
            )
            cab_booking.save()
            
            # Clear session
            for key in ['cab_details', 'pickup_location', 'dropoff_location', 'pickup_lat', 
                       'pickup_lng', 'dropoff_lat', 'dropoff_lng', 'distance_km']:
                request.session.pop(key, None)
            
            # Build admin notification — Single link only
            admin_number = settings.WHATSAPP_ADMIN_NUMBER
            admin_msg = (
                f"🚖 *New Cab Booking — Om Muruga Travels*\n\n"
                f"*From:* {cab_booking.name}\n"
                f"*Phone:* {cab_booking.phone}\n"
                f"*Pickup:* {cab_booking.pickup_location}\n"
                f"*Drop:* {cab_booking.dropoff_location}\n"
                f"*Date:* {cab_booking.travel_date}\n"
                f"*Distance:* {cab_booking.distance_km} km\n"
                f"*Total Fare:* ₹{cab_booking.total_fare}\n"
                f"*Advance Paid:* ₹{cab_booking.advance_amount}\n\n"
                f"🔗 {request.build_absolute_uri(f'/cab-booking/verify/{cab_booking.approve_token}/')}"
            )
            whatsapp_url = f"https://wa.me/{admin_number}?text={urllib.parse.quote(admin_msg)}"
            
            messages.success(request, "🎉 Cab booking confirmed! Notifying admin...")
            return render(request, 'booking/cab_confirmation_done.html', {
                'booking': cab_booking,
                'whatsapp_url': whatsapp_url,
            })
    else:
        form = CabBookingConfirmationForm()
    
    return render(request, 'booking/cab_confirmation.html', {
        'details': details,
        'pickup_location': pickup_location,
        'dropoff_location': dropoff_location,
        'distance_km': distance_km,
        'fare_per_km': fare_per_km,
        'total_fare': total_fare,
        'remaining_fare': total_fare - 100,
        'form': form,
    })


# ─── User Dashboard ───────────────────────────────────────────────────────────

@login_required
def user_dashboard_view(request):
    car_bookings = Booking.objects.filter(user=request.user).select_related('car')
    cab_bookings = CabBooking.objects.filter(user=request.user)
    
    # Combine both bookings for chronological display
    all_bookings = list(car_bookings) + list(cab_bookings)
    # Sort by creation date (newest first)
    all_bookings.sort(key=lambda x: x.created_at, reverse=True)
    
    return render(request, 'dashboard/user.html', {
        'car_bookings': car_bookings,
        'cab_bookings': cab_bookings,
        'all_bookings': all_bookings,
    })


# ─── Admin Dashboard ──────────────────────────────────────────────────────────

@admin_required
def admin_dashboard_view(request):
    car_bookings = Booking.objects.select_related('user', 'car').all()
    cab_bookings = CabBooking.objects.select_related('user').all()
    
    # Combine stats from both
    car_total = car_bookings.count()
    car_pending = car_bookings.filter(status='pending').count()
    car_approved = car_bookings.filter(status='approved').count()
    car_rejected = car_bookings.filter(status='rejected').count()
    
    cab_total = cab_bookings.count()
    cab_pending = cab_bookings.filter(status='pending').count()
    cab_approved = cab_bookings.filter(status='approved').count()
    cab_rejected = cab_bookings.filter(status='rejected').count()
    
    total = car_total + cab_total
    pending = car_pending + cab_pending
    approved = car_approved + cab_approved
    rejected = car_rejected + cab_rejected
    
    return render(request, 'admin_panel/dashboard.html', {
        'car_bookings': car_bookings,
        'cab_bookings': cab_bookings,
        'total': total,
        'pending': pending,
        'approved': approved,
        'rejected': rejected,
        'car_total': car_total,
        'cab_total': cab_total,
    })


@admin_required
def admin_booking_detail_view(request, booking_id):
    """Admin booking detail with WhatsApp notification URLs"""
    import urllib.parse
    booking = get_object_or_404(Booking, id=booking_id)

    customer_number = '91' + booking.phone.strip().replace(' ', '').replace('+91', '').replace('+', '')

    # ── Approval WhatsApp message ────────────────────
    approved_msg = (
        f"🎉 *Booking Approved — Om Muruga Travels*\n\n"
        f"Dear {booking.name},\n\n"
        f"Your booking has been *APPROVED* ✅\n\n"
        f"*Booking Details:*\n"
        f"🚗 Car: {booking.car.name}\n"
        f"📋 Type: {booking.get_booking_type_display()}\n"
        f"📅 From: {booking.from_date}\n"
        f"📅 To: {booking.to_date}\n"
        f"📍 Location: {booking.location}\n"
        f"💰 Advance Paid: ₹{booking.advance_amount}\n\n"
        f"Please be ready at your pickup location on time.\n\n"
        f"For any queries, contact us anytime.\n"
        f"Thank you for choosing *Om Muruga Travels!* 🙏"
    )

    # ── Rejection WhatsApp message ───────────────────
    rejected_msg = (
        f"❌ *Booking Update — Om Muruga Travels*\n\n"
        f"Dear {booking.name},\n\n"
        f"We regret to inform you that your booking has been *REJECTED*.\n\n"
        f"*Booking Details:*\n"
        f"🚗 Car: {booking.car.name}\n"
        f"📅 From: {booking.from_date}\n"
        f"📅 To: {booking.to_date}\n\n"
        f"This may be due to vehicle unavailability or document issues.\n\n"
        f"Please contact us for more details or to make a new booking.\n"
        f"📞 We're here to help!\n\n"
        f"*Om Muruga Travels* 🚗"
    )

    whatsapp_approved_url = f"https://wa.me/{customer_number}?text={urllib.parse.quote(approved_msg)}"
    whatsapp_rejected_url = f"https://wa.me/{customer_number}?text={urllib.parse.quote(rejected_msg)}"

    return render(request, 'admin_panel/booking_detail.html', {
        'booking': booking,
        'whatsapp_approved_url': whatsapp_approved_url,
        'whatsapp_rejected_url': whatsapp_rejected_url,
    })


@admin_required
def admin_update_status_view(request, booking_id):
    """Approve or Reject a booking and prepare WhatsApp notification"""
    booking = get_object_or_404(Booking, id=booking_id)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in ['approved', 'rejected', 'pending']:
            booking.status = new_status
            booking.save()
            messages.success(request, f"Booking #{booking_id} marked as {new_status}.")
    return redirect('admin_booking_detail', booking_id=booking_id)

@admin_required
def admin_car_list_view(request):
    cars = Car.objects.select_related('category').all()
    return render(request, 'admin_panel/car_list.html', {'cars': cars})


@admin_required
def admin_car_add_view(request):
    form = CarForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Car added successfully.")
        return redirect('admin_car_list')
    return render(request, 'admin_panel/car_form.html', {'form': form, 'title': 'Add Car'})


@admin_required
def admin_car_edit_view(request, car_id):
    car  = get_object_or_404(Car, id=car_id)
    form = CarForm(request.POST or None, request.FILES or None, instance=car)
    if form.is_valid():
        form.save()
        messages.success(request, "Car updated successfully.")
        return redirect('admin_car_list')
    return render(request, 'admin_panel/car_form.html', {'form': form, 'title': 'Edit Car', 'car': car})


@admin_required
def admin_car_delete_view(request, car_id):
    car = get_object_or_404(Car, id=car_id)
    if request.method == 'POST':
        car.delete()
        messages.success(request, "Car deleted.")
    return redirect('admin_car_list')

        

# ─── QR Scan Views ────────────────────────────────────────────────────────────

@admin_required
@admin_required
def admin_scan_view(request):
    """Admin QR scanner page — opens camera on phone"""
    return render(request, 'admin_panel/scan.html')


@admin_required
def admin_scan_verify_view(request, qr_token):
    """After QR scan — show booking details with Taken/Returned buttons"""
    booking = get_object_or_404(Booking, qr_token=qr_token)
    return render(request, 'admin_panel/scan_verify.html', {'booking': booking})


@admin_required
def admin_scan_action_view(request, qr_token):
    """Handle Taken / Returned action after scan"""
    booking = get_object_or_404(Booking, qr_token=qr_token)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'taken' and booking.status == 'approved':
            booking.status = 'taken'
            booking.save()
            messages.success(request, f"✅ {booking.name}'s car marked as TAKEN.")
        elif action == 'returned' and booking.status == 'taken':
            booking.status = 'returned'
            booking.save()
            messages.success(request, f"🔁 {booking.name}'s car marked as RETURNED.")
        else:
            messages.error(request, "Invalid action for current booking status.")
    return redirect('admin_scan_verify', qr_token=qr_token)


# ─── API Endpoints ────────────────────────────────────────────────────────────

def api_booking_token_view(request, booking_id):
    """API endpoint to get booking token from booking ID"""
    try:
        booking = Booking.objects.get(id=booking_id)
        return JsonResponse({'token': booking.qr_token or ''})
    except Booking.DoesNotExist:
        return JsonResponse({'token': None}, status=404)


@login_required
def api_calculate_distance_view(request):
    """
    Calculate ACTUAL ROAD DISTANCE using OSRM (Open Source Routing Machine).
    Returns: distance (km), duration, route geometry for map drawing
    
    OSRM API: https://router.project-osrm.org/route/v1/driving
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        pickup_lat = float(data.get('pickup_lat'))
        pickup_lng = float(data.get('pickup_lng'))
        dropoff_lat = float(data.get('dropoff_lat'))
        dropoff_lng = float(data.get('dropoff_lng'))
        
        # Validate coordinates
        if not all([-90 <= pickup_lat <= 90, -180 <= pickup_lng <= 180, 
                   -90 <= dropoff_lat <= 90, -180 <= dropoff_lng <= 180]):
            return JsonResponse({'error': 'Invalid coordinates'}, status=400)
        
        # ========== OSRM ROUTING (ACTUAL ROAD DISTANCE) ==========
        import requests
        
        # OSRM requires: lng,lat format (NOT lat,lng)
        osrm_url = f"{settings.OSRM_API_URL}/{pickup_lng},{pickup_lat};{dropoff_lng},{dropoff_lat}"
        
        # Request full geometry for route drawing on map
        params = {
            'overview': 'full',      # Get full route geometry for polyline
            'geometries': 'geojson'  # Return GeoJSON format
        }
        
        try:
            response = requests.get(osrm_url, params=params, timeout=10)
            response.raise_for_status()  # Raise exception for bad status codes
            result = response.json()
            
            if result.get('code') != 'Ok':
                return JsonResponse({
                    'error': f"OSRM routing failed: {result.get('code')} - {result.get('message', 'Unknown error')}"
                }, status=400)
            
            if not result.get('routes'):
                return JsonResponse({'error': 'No route found between locations'}, status=400)
            
            route = result['routes'][0]
            distance_meters = route['distance']
            duration_seconds = route['duration']
            distance_km = round(distance_meters / 1000, 2)
            
            # Get route geometry for map drawing
            route_geometry = route.get('geometry', {}).get('coordinates', [])
            
            # ========== STORE IN SESSION ==========
            request.session['pickup_lat'] = str(pickup_lat)
            request.session['pickup_lng'] = str(pickup_lng)
            request.session['dropoff_lat'] = str(dropoff_lat)
            request.session['dropoff_lng'] = str(dropoff_lng)
            request.session['distance_km'] = str(distance_km)
            request.session['pickup_location'] = data.get('pickup_location', 'Selected Location')
            request.session['dropoff_location'] = data.get('dropoff_location', 'Selected Location')
            
            # ========== CALCULATE FARE ==========
            fare = round(distance_km * 13.00, 2)
            
            # Calculate duration in minutes
            duration_minutes = round(duration_seconds / 60)
            
            return JsonResponse({
                'success': True,
                'distance_km': distance_km,
                'duration_minutes': duration_minutes,
                'fare': fare,
                'route_geometry': route_geometry,  # For drawing polyline on map
                'message': f'Accurate road distance: {distance_km} km using OSRM'
            })
        
        except requests.exceptions.RequestException as e:
            return JsonResponse({
                'error': f'Unable to calculate route: {str(e)}. Make sure OSRM is accessible.'
            }, status=400)
    
    except Exception as e:
        import traceback
        print(f"Distance calculation error: {str(e)}")
        print(traceback.format_exc())
        return JsonResponse({'error': f'Error: {str(e)}'}, status=400)


# ─── Driver QR Code Scanner & Verification ────────────────────────────────────

@login_required
def driver_verify_booking_view(request):
    """Driver enters 12-digit booking code to verify ride"""
    if request.method == 'POST':
        booking_code = request.POST.get('booking_code', '').strip()
        
        # Validate code format (12 digits)
        if not booking_code or len(booking_code) != 12 or not booking_code.isdigit():
            messages.error(request, "❌ Please enter a valid 12-digit booking code")
            return render(request, 'booking/driver_verify_code.html')
        
        # Find cab booking by code
        try:
            cab_booking = CabBooking.objects.get(booking_code=booking_code, status='approved')
        except CabBooking.DoesNotExist:
            messages.error(request, "❌ Booking code not found or already verified. Please check and try again.")
            return render(request, 'booking/driver_verify_code.html')
        
        # Check if already verified (one-time use)
        if cab_booking.verified_at is not None:
            messages.warning(request, f"⚠️ This booking was already verified at {cab_booking.verified_at.strftime('%H:%M:%S')}")
            return render(request, 'booking/driver_code_already_verified.html', {
                'booking': cab_booking,
            })
        
        # Show confirmation with booking details
        remaining_fare = cab_booking.total_fare - cab_booking.advance_amount
        return render(request, 'booking/driver_verify_details.html', {
            'booking': cab_booking,
            'remaining_fare': remaining_fare,
            'show_details': True,
        })
    
    return render(request, 'booking/driver_verify_code.html')


@login_required
def driver_confirm_ride_view(request, booking_code):
    """Driver confirms ride details and starts the journey"""
    # Validate code format
    if not booking_code or len(booking_code) != 12 or not booking_code.isdigit():
        messages.error(request, "❌ Invalid booking code")
        return redirect('driver_verify_booking')
    
    # Get cab booking
    try:
        cab_booking = CabBooking.objects.get(booking_code=booking_code, status='approved')
    except CabBooking.DoesNotExist:
        messages.error(request, "❌ Booking not found")
        return redirect('driver_verify_booking')
    
    # Check if already verified
    if cab_booking.verified_at is not None:
        messages.warning(request, "⚠️ This booking was already verified")
        return redirect('driver_verify_booking')
    
    if request.method == 'POST':
        # Driver confirmed the booking and started ride
        cab_booking.status = 'verified'
        cab_booking.verified_at = timezone.now()
        cab_booking.save()
        
        # Send admin notification
        admin_number = settings.WHATSAPP_ADMIN_NUMBER
        admin_msg = (
            f"✅ *Cab Booking Verified by Driver*\n\n"
            f"*Booking ID:* {cab_booking.id}\n"
            f"*Code:* {cab_booking.booking_code}\n"
            f"*Driver:* {request.user.phone}\n"
            f"*Customer:* {cab_booking.name}\n"
            f"*Pickup:* {cab_booking.pickup_location}\n"
            f"*Drop:* {cab_booking.dropoff_location}\n"
            f"*Distance:* {cab_booking.distance_km} km\n"
            f"*Fare:* ₹{cab_booking.total_fare}"
        )
        whatsapp_url = f"https://wa.me/{admin_number}?text={urllib.parse.quote(admin_msg)}"
        
        remaining_fare = cab_booking.total_fare - cab_booking.advance_amount
        messages.success(request, "🎉 Ride started! Notifying admin...")
        return render(request, 'booking/driver_ride_started.html', {
            'booking': cab_booking,
            'remaining_fare': remaining_fare,
            'whatsapp_url': whatsapp_url,
        })
    
    remaining_fare = cab_booking.total_fare - cab_booking.advance_amount
    return render(request, 'booking/driver_verify_details.html', {
        'booking': cab_booking,
        'remaining_fare': remaining_fare,
        'show_confirm_button': True,
    })


# ─── Admin Cab Booking Verification ───────────────────────────────────────────

def admin_cab_booking_verify_view(request, token):
    """
    ONE link for admin — Login → View cab booking → Approve/Reject
    """
    # Step 1 — Admin login check
    if not is_magic_admin(request):
        return redirect(f'/admin-magic-login/?next=/cab-booking/verify/{token}/')

    # Get cab booking via approve_token
    cab_booking = get_object_or_404(CabBooking, approve_token=token)

    # Already processed
    if cab_booking.status in ['approved', 'verified', 'completed', 'rejected']:
        return render(request, 'magic/cab_already_done.html', {
            'booking': cab_booking,
            'action': cab_booking.status,
        })

    # Handle POST — Approve or Reject
    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'approve':
            from .utils import generate_booking_code
            cab_booking.status = 'approved'
            cab_booking.booking_code = generate_booking_code()
            cab_booking.save()

            # Customer WhatsApp with 12-digit booking code
            customer_number = '91' + cab_booking.phone.strip().replace('+91', '').replace('+', '').replace(' ', '')
            wa_message = (
                f"✅ *Booking Confirmed — Om Muruga Travels*\n\n"
                f"*Booking ID:* {cab_booking.id}\n"
                f"*Pickup:* {cab_booking.pickup_location}\n"
                f"*Drop:* {cab_booking.dropoff_location}\n"
                f"*Travel Date:* {cab_booking.travel_date}\n"
                f"*Distance:* {cab_booking.distance_km} km\n"
                f"*Total Fare:* ₹{cab_booking.total_fare}\n"
                f"*Advance Paid:* ₹{cab_booking.advance_amount}\n\n"
                f"🔐 *Booking Code (Share with Driver):*\n"
                f"*{cab_booking.booking_code}*\n\n"
                f"Driver will enter this code to confirm the ride."
            )
            whatsapp_url = f"https://wa.me/{customer_number}?text={urllib.parse.quote(wa_message)}"

            # Clear magic session
            request.session.pop('admin_magic_verified', None)

            return render(request, 'magic/cab_approved.html', {
                'booking': cab_booking,
                'whatsapp_url': whatsapp_url,
            })

        elif action == 'reject':
            cab_booking.status = 'rejected'
            cab_booking.save()

            # Customer WhatsApp
            customer_number = '91' + cab_booking.phone.strip().replace('+91', '').replace('+', '').replace(' ', '')
            wa_message = (
                f"❌ *Booking Rejected — Om Muruga Travels*\\n\\n"
                f"Your cab booking #{cab_booking.id} has been rejected.\\n"
                f"Please contact support or try booking again.\\n\\n"
                f"📞 If you have questions, please call or WhatsApp."
            )
            whatsapp_url = f"https://wa.me/{customer_number}?text={urllib.parse.quote(wa_message)}"

            # Clear magic session
            request.session.pop('admin_magic_verified', None)

            return render(request, 'magic/cab_rejected.html', {
                'booking': cab_booking,
                'whatsapp_url': whatsapp_url,
            })

    # GET — Show booking details with approve/reject form
    remaining_fare = cab_booking.total_fare - cab_booking.advance_amount
    
    return render(request, 'magic/cab_confirm_approve.html', {
        'booking': cab_booking,
        'remaining_fare': remaining_fare,
    })


# ─── Admin Magic Link Login ───────────────────────────────────────────────────

def admin_magic_login_view(request):
    """
    Separate admin login for magic approve/reject links.
    Uses phone + password (not OTP).
    """
    next_url = request.GET.get('next', '')
    error    = None

    if request.method == 'POST':
        phone    = request.POST.get('phone', '').strip()
        password = request.POST.get('password', '').strip()
        next_url = request.POST.get('next', '')

        # Check admin user
        try:
            user = User.objects.get(phone=phone, is_admin=True)
            if user.check_password(password):
                # Store admin verified in session
                request.session['admin_magic_verified'] = True
                request.session['admin_magic_phone']    = phone
                # Redirect to original approve/reject link
                if next_url:
                    return redirect(next_url)
                return redirect('admin_dashboard')
            else:
                error = "Wrong password. Access denied."
        except User.DoesNotExist:
            error = "No admin found with this phone number."

    return render(request, 'magic/admin_login.html', {
        'next_url': next_url,
        'error': error,
    })


def admin_magic_logout_view(request):
    """Clear magic session"""
    request.session.pop('admin_magic_verified', None)
    request.session.pop('admin_magic_phone', None)
    return redirect('home')


def admin_booking_verify_view(request, token):
    """
    ONE link for admin — Login → View docs → Approve/Reject
    """
    from .utils import generate_qr_code, build_customer_approved_whatsapp, build_customer_rejected_whatsapp

    # Step 1 — Admin login check
    if not is_magic_admin(request):
        return redirect(f'/admin-magic-login/?next=/booking/verify/{token}/')

    # Get booking via approve_token
    booking = get_object_or_404(Booking, approve_token=token)

    # Already processed
    if booking.status in ['approved', 'taken', 'returned', 'rejected']:
        return render(request, 'magic/already_done.html', {
            'booking': booking,
            'action': booking.status,
        })

    # Handle POST — Approve or Reject
    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'approve':
            booking.status = 'approved'
            generate_qr_code(booking, request)
            booking.save()

            # Customer WhatsApp
            customer_number = '91' + booking.phone.strip().replace('+91', '').replace('+', '').replace(' ', '')
            wa_message      = build_customer_approved_whatsapp(booking, request)
            whatsapp_url    = f"https://wa.me/{customer_number}?text={urllib.parse.quote(wa_message)}"

            # Clear magic session
            request.session.pop('admin_magic_verified', None)

            return render(request, 'magic/approved.html', {
                'booking': booking,
                'whatsapp_url': whatsapp_url,
            })

        elif action == 'reject':
            booking.status = 'rejected'
            booking.save()

            # Customer WhatsApp
            customer_number = '91' + booking.phone.strip().replace('+91', '').replace('+', '').replace(' ', '')
            wa_message      = build_customer_rejected_whatsapp(booking)
            whatsapp_url    = f"https://wa.me/{customer_number}?text={urllib.parse.quote(wa_message)}"

            # Clear magic session
            request.session.pop('admin_magic_verified', None)

            return render(request, 'magic/rejected.html', {
                'booking': booking,
                'whatsapp_url': whatsapp_url,
            })

    # GET — Show booking details + documents + approve/reject buttons
    return render(request, 'magic/verify_booking.html', {
        'booking': booking,
        'token': token,
    })