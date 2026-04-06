# booking/utils.py

import uuid
import qrcode
import urllib.parse
from io import BytesIO
from django.core.files.base import ContentFile
from django.conf import settings


def generate_token():
    """Generate a unique secret token"""
    return uuid.uuid4().hex


def generate_qr_code(booking, request):
    """QR contains only the token — no URL"""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    # Store ONLY token in QR — not full URL
    qr.add_data(booking.qr_token)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#c9a84c", back_color="#111111")

    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)

    filename = f'qr_booking_{booking.id}.png'
    booking.qr_code_image.save(
        filename,
        ContentFile(buffer.read()),
        save=False
    )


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
    Build WhatsApp message for customer after approval with QR link.
    """
    qr_url = request.build_absolute_uri(booking.qr_code_image.url)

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
        f"{qr_url}\n\n"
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