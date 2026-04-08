# booking/utils.py

import uuid
import random
import urllib.parse
from django.conf import settings


def generate_token():
    """Generate a unique secret token for approve/reject links"""
    return uuid.uuid4().hex


def generate_booking_code():
    """Generate a 12-digit booking code for driver verification"""
    return ''.join([str(random.randint(0, 9)) for _ in range(12)])


def build_admin_whatsapp_message(booking, request):
    """
    Simple WhatsApp message for admin with ONE link only.
    """
    verify_url = request.build_absolute_uri(
        f'/booking/verify/{booking.approve_token}/'
    )

    message = (
        f"🚗 *New Booking — Om Muruga Travels*\n\n"
        f"*From:* {booking.name}\n"
        f"*Phone:* {booking.phone}\n"
        f"*Car:* {booking.car.name}\n"
        f"*Type:* {booking.get_booking_type_display()}\n"
        f"*Dates:* {booking.from_date} → {booking.to_date}\n"
        f"*Location:* {booking.location}\n\n"
        f"📋 *View Details & Decide:*\n"
        f"{verify_url}"
    )
    return message


def build_customer_approved_whatsapp(booking, request):
    """
    Build WhatsApp message for customer after approval with QR verification link.
    """
    # Verification link that contains the token (for admin to scan)
    qr_verify_link = request.build_absolute_uri(
        f'/admin-panel/scan/verify/{booking.qr_token}/'
    )
    qr_image_url = request.build_absolute_uri(booking.qr_code_image.url)

    message = (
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
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📲 *Your Pickup QR Code:*\n"
        f"{qr_image_url}\n\n"
        f"🔗 *OR Click here for quick verification:*\n"
        f"{qr_verify_link}\n\n"
        f"⚠️ *Important:*\n"
        f"• Screenshot this QR code\n"
        f"• Show it to admin at pickup\n"
        f"• Without QR, car will not be given\n"
        f"━━━━━━━━━━━━━━━━━━\n\n"
        f"Thank you for choosing *Om Muruga Travels!* 🙏"
    )
    return message


def build_customer_rejected_whatsapp(booking):
    """
    Build WhatsApp message for customer after rejection.
    """
    message = (
        f"❌ *Booking Update — Om Muruga Travels*\n\n"
        f"Dear {booking.name},\n\n"
        f"We regret that your booking has been *REJECTED*.\n\n"
        f"*Booking Details:*\n"
        f"🚗 Car: {booking.car.name}\n"
        f"📅 From: {booking.from_date}\n"
        f"📅 To: {booking.to_date}\n\n"
        f"This may be due to:\n"
        f"• Document issues\n"
        f"• Vehicle unavailability\n\n"
        f"Please contact us for a new booking.\n"
        f"📞 We're happy to help!\n\n"
        f"*Om Muruga Travels* 🚗"
    )
    return message


def generate_qr_code(booking, request):
    """
    Generate QR code for booking verification.
    """
    import io
    import qrcode
    from django.core.files.base import ContentFile
    
    # Generate unique token if not already present
    if not booking.qr_token:
        booking.qr_token = generate_token()
        # Save to ensure token is persisted
        booking.save(update_fields=['qr_token'])
    
    # Build verification URL that will be encoded in QR code
    verify_url = request.build_absolute_uri(
        f'/admin-panel/scan/verify/{booking.qr_token}/'
    )
    
    # Create QR code
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=2,
    )
    qr.add_data(verify_url)
    qr.make(fit=True)
    
    # Generate image
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert to file
    img_io = io.BytesIO()
    img.save(img_io, format='PNG')
    img_io.seek(0)
    
    # Save to booking
    filename = f'qr_{booking.id}_{booking.qr_token[:8]}.png'
    booking.qr_code_image.save(filename, ContentFile(img_io.getvalue()), save=False)