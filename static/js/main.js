// static/js/main.js

// Mobile nav toggle
document.getElementById('hamburger')?.addEventListener('click', () => {
  document.querySelector('.nav-links')?.classList.toggle('open');
});

// Auto-dismiss messages after 5 seconds
setTimeout(() => {
  document.querySelectorAll('.message').forEach(m => m.remove());
}, 5000);

// Booking type card selection highlight
document.querySelectorAll('.booking-type-option input').forEach(radio => {
  radio.addEventListener('change', () => {
    document.querySelectorAll('.type-card').forEach(c => c.style.borderColor = '');
  });
});

// File input label update
document.querySelectorAll('.file-input').forEach(input => {
  input.addEventListener('change', function () {
    const label = this.previousElementSibling;
    if (label && this.files[0]) {
      label.textContent = `✅ ${this.files[0].name}`;
    }
  });
});