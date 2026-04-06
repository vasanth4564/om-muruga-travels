# booking/views.py

import random
import datetime
import urllib.parse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.conf import settings
from django.db.models import Q
from django.http import JsonResponse

from .models import User, OTP, Car, CarCategory, Booking
from .forms import (PhoneForm, OTPForm, RegisterForm, BookingTypeForm,
                    BookingDetailsForm, DocumentUploadForm, TermsForm,
                    CarForm, CarCategoryForm)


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
    logout(request)
    messages.success(request, "Logged out successfully.")
    return redirect('home')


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
    """Step 1: Choose Self Driving or Rental"""
    car  = get_object_or_404(Car, id=car_id)
    form = BookingTypeForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        request.session['booking_type'] = form.cleaned_data['booking_type']
        request.session['booking_car_id'] = car_id
        return redirect('booking_details', car_id=car_id)
    return render(request, 'booking/step1_type.html', {'form': form, 'car': car})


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


# ─── User Dashboard ───────────────────────────────────────────────────────────

@login_required
def user_dashboard_view(request):
    bookings = Booking.objects.filter(user=request.user).select_related('car')
    return render(request, 'dashboard/user.html', {'bookings': bookings})


# ─── Admin Dashboard ──────────────────────────────────────────────────────────

@admin_required
def admin_dashboard_view(request):
    bookings   = Booking.objects.select_related('user', 'car').all()
    total      = bookings.count()
    pending    = bookings.filter(status='pending').count()
    approved   = bookings.filter(status='approved').count()
    rejected   = bookings.filter(status='rejected').count()
    return render(request, 'admin_panel/dashboard.html', {
        'bookings': bookings,
        'total': total, 'pending': pending,
        'approved': approved, 'rejected': rejected,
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