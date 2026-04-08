# booking/forms.py

from django import forms
from .models import Booking, Car, CarCategory, CabBooking
import datetime


class PhoneForm(forms.Form):
    """Step 1 of login: enter phone number"""
    phone = forms.CharField(
        max_length=15,
        widget=forms.TextInput(attrs={
            'placeholder': 'Enter your mobile number',
            'class': 'form-input',
            'pattern': '[0-9]{10}',
        })
    )

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        if not phone.isdigit() or len(phone) < 10:
            raise forms.ValidationError("Enter a valid 10-digit phone number.")
        return phone


class OTPForm(forms.Form):
    """Step 2 of login: enter OTP"""
    otp = forms.CharField(
        max_length=6,
        widget=forms.TextInput(attrs={
            'placeholder': 'Enter 6-digit OTP',
            'class': 'form-input otp-input',
            'autocomplete': 'one-time-code',
        })
    )


class RegisterForm(forms.Form):
    """Registration form for new users"""
    name  = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Full Name'}))
    email = forms.EmailField(required=False, widget=forms.EmailInput(attrs={'class': 'form-input', 'placeholder': 'Email (optional)'}))


class BookingTypeForm(forms.Form):
    """Step 1 of booking: choose type"""
    BOOKING_TYPE_CHOICES = [
        ('self_driving', 'Self Driving'),
        ('rental',       'Rental'),
    ]
    booking_type = forms.ChoiceField(
        choices=BOOKING_TYPE_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'booking-type-radio'})
    )


class BookingDetailsForm(forms.Form):
    """Step 2 of booking: fill details"""
    name      = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Full Name'}))
    phone     = forms.CharField(max_length=15,  widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Phone Number'}))
    alt_phone = forms.CharField(max_length=15, required=False, widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Alternate Phone (optional)'}))
    email     = forms.EmailField(required=False, widget=forms.EmailInput(attrs={'class': 'form-input', 'placeholder': 'Email (optional)'}))
    location  = forms.CharField(max_length=200, widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Pickup Location'}))
    from_date = forms.DateField(widget=forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}))
    to_date   = forms.DateField(widget=forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}))

    def clean(self):
        cleaned = super().clean()
        from_date = cleaned.get('from_date')
        to_date   = cleaned.get('to_date')
        if from_date and to_date:
            if from_date < datetime.date.today():
                raise forms.ValidationError("From date cannot be in the past.")
            if to_date < from_date:
                raise forms.ValidationError("To date must be after from date.")
        return cleaned


class DocumentUploadForm(forms.Form):
    """Step 3 of booking: upload documents"""
    aadhar_image  = forms.ImageField(widget=forms.FileInput(attrs={'class': 'file-input', 'accept': 'image/*'}))
    license_image = forms.ImageField(widget=forms.FileInput(attrs={'class': 'file-input', 'accept': 'image/*'}))


class TermsForm(forms.Form):
    """Step 4 of booking: accept T&C"""
    terms_accepted = forms.BooleanField(
        required=True,
        error_messages={'required': 'You must accept the Terms & Conditions to proceed.'},
        widget=forms.CheckboxInput(attrs={'class': 'terms-checkbox'})
    )


# Admin forms
class CarForm(forms.ModelForm):
    class Meta:
        model  = Car
        fields = ['category', 'name', 'image', 'price_per_day', 'fuel_type', 'transmission', 'description', 'is_available']
        widgets = {field: forms.TextInput(attrs={'class': 'form-input'}) for field in ['name', 'fuel_type', 'transmission']}


class CarCategoryForm(forms.ModelForm):
    class Meta:
        model  = CarCategory
        fields = ['name', 'seat_type', 'description']


# ─── Cab Booking Forms ────────────────────────────────────────────────────────

class CabBookingForm(forms.Form):
    """Cab booking form with map-based location selection"""
    name             = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Full Name'}))
    phone            = forms.CharField(max_length=15, widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Phone Number'}))
    alt_phone        = forms.CharField(max_length=15, required=False, widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Alternate Phone (optional)'}))
    email            = forms.EmailField(required=False, widget=forms.EmailInput(attrs={'class': 'form-input', 'placeholder': 'Email (optional)'}))
    travel_date      = forms.DateField(widget=forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}))

    def clean(self):
        cleaned = super().clean()
        travel_date = cleaned.get('travel_date')
        if travel_date and travel_date < datetime.date.today():
            raise forms.ValidationError("Travel date cannot be in the past.")
        return cleaned


class CabBookingConfirmationForm(forms.Form):
    """Confirmation form for cab booking"""
    terms_accepted = forms.BooleanField(
        required=True,
        error_messages={'required': 'You must accept the Terms & Conditions to proceed.'},
        widget=forms.CheckboxInput(attrs={'class': 'terms-checkbox'})
    )