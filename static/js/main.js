// static/js/main.js

// ─── Mobile nav toggle ──────────────────────────────
document.getElementById('hamburger')?.addEventListener('click', () => {
  document.querySelector('.nav-links')?.classList.toggle('open');
});

// ─── Auto-dismiss messages ──────────────────────────
setTimeout(() => {
  document.querySelectorAll('.message').forEach(m => m.remove());
}, 5000);

// ─── Booking type card selection ────────────────────
document.querySelectorAll('.booking-type-option input').forEach(radio => {
  radio.addEventListener('change', () => {
    document.querySelectorAll('.type-card').forEach(c => c.style.borderColor = '');
  });
});

// ─── File input label update ────────────────────────
document.querySelectorAll('.file-input').forEach(input => {
  input.addEventListener('change', function () {
    const label = this.previousElementSibling;
    if (label && this.files[0]) {
      label.textContent = `✅ ${this.files[0].name}`;
    }
  });
});

// ─── User Dropdown Menu ─────────────────────────────
function initUserDropdown() {
  const userBtn = document.getElementById('userDropdownBtn');
  const dropdownMenu = document.getElementById('userDropdownMenu');
  const logoutBtn = document.getElementById('logoutBtn');
  const logoutForm = document.getElementById('logoutForm');

  if (!userBtn || !dropdownMenu) return;

  // Toggle dropdown on button click
  userBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    dropdownMenu.classList.toggle('open');
  });

  // Close dropdown when clicking outside
  document.addEventListener('click', (e) => {
    if (!e.target.closest('.nav-user-dropdown')) {
      dropdownMenu.classList.remove('open');
    }
  });

  // Logout button click
  if (logoutBtn) {
    logoutBtn.addEventListener('click', (e) => {
      e.preventDefault();
      showConfirmationModal(
        'Logout Confirmation',
        'Are you sure you want to logout?',
        'Yes, Logout',
        () => {
          if (logoutForm) {
            logoutForm.submit();
          }
        }
      );
    });
  }
}

// ─── Modal Confirmation Popup ───────────────────────
function showConfirmationModal(title, message, confirmText = 'Confirm', onConfirm = null) {
  // Check if modal already exists
  let modal = document.getElementById('confirmModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'confirmModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-content">
        <h2 class="modal-header"></h2>
        <p class="modal-body"></p>
        <div class="modal-actions">
          <button class="modal-btn modal-btn-cancel" id="modalCancelBtn">Cancel</button>
          <button class="modal-btn modal-btn-confirm" id="modalConfirmBtn"></button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
  }

  // Update modal content
  modal.querySelector('.modal-header').textContent = title;
  modal.querySelector('.modal-body').textContent = message;
  modal.querySelector('#modalConfirmBtn').textContent = confirmText;

  // Show modal
  modal.classList.add('open');

  // Cancel button
  const cancelBtn = modal.querySelector('#modalCancelBtn');
  const confirmBtn = modal.querySelector('#modalConfirmBtn');

  const closeModal = () => {
    modal.classList.remove('open');
    cancelBtn.removeEventListener('click', closeModal);
    confirmBtn.removeEventListener('click', handleConfirm);
  };

  const handleConfirm = () => {
    closeModal();
    if (onConfirm && typeof onConfirm === 'function') {
      onConfirm();
    }
  };

  cancelBtn.addEventListener('click', closeModal);
  confirmBtn.addEventListener('click', handleConfirm);

  // Close on background click
  modal.addEventListener('click', (e) => {
    if (e.target === modal) {
      closeModal();
    }
  });
}

// ─── Booking Cancellation ───────────────────────────
function initCancelBooking() {
  const cancelButtons = document.querySelectorAll('.btn-cancel-booking');
  
  cancelButtons.forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      const bookingId = btn.getAttribute('data-booking-id');
      const bookingType = btn.getAttribute('data-booking-type');

      showConfirmationModal(
        'Cancel Booking',
        'Are you sure you want to cancel this booking? This action cannot be undone.',
        'Yes, Cancel Booking',
        () => {
          cancelBooking(bookingId, bookingType, btn);
        }
      );
    });
  });
}

// ─── Booking Cancellation ───────────────────────────
function initCancelBooking() {
  const cancelButtons = document.querySelectorAll('.btn-cancel-booking');
  
  console.log(`[CANCEL BOOKING] Found ${cancelButtons.length} cancel button(s)`);
  
  cancelButtons.forEach((btn, index) => {
    console.log(`[CANCEL BOOKING] Initializing button ${index + 1}`);
    
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      
      const bookingId = btn.getAttribute('data-booking-id');
      const bookingType = btn.getAttribute('data-booking-type');
      
      console.log(`[CANCEL BOOKING] Cancel clicked for booking ${bookingId} (type: ${bookingType})`);

      showConfirmationModal(
        'Cancel Booking',
        'Are you sure you want to cancel this booking? This action cannot be undone.',
        'Yes, Cancel Booking',
        () => {
          console.log(`[CANCEL BOOKING] User confirmed cancellation`);
          cancelBooking(bookingId, bookingType, btn);
        }
      );
    });
  });
}

function cancelBooking(bookingId, bookingType, button) {
  console.log(`[CANCEL] Starting for booking ${bookingId}`);
  
  button.disabled = true;
  button.textContent = 'Cancelling...';
  
  const url = bookingType === 'cab' 
    ? `/booking/cab-booking/${bookingId}/cancel/`
    : `/booking/booking/${bookingId}/cancel/`;

  console.log(`[CANCEL] POST to: ${url}`);
  console.log(`[CANCEL] CSRF Token present: ${getCsrfToken() ? 'YES' : 'NO'}`);

  fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': getCsrfToken(),
    },
    credentials: 'same-origin',
    body: JSON.stringify({}),
  })
  .then(response => {
    console.log(`[CANCEL] Response status: ${response.status}`);
    if (response.status === 200) {
      return response.json();
    } else {
      return response.json().then(data => {
        throw new Error(data.message || `Error: ${response.status}`);
      });
    }
  })
  .then(data => {
    console.log(`[CANCEL] Response:`, data);
    
    if (data.success === true || data.success === 'true') {
      console.log(`[CANCEL] SUCCESS - Reloading page now`);
      showMessage('✅ Booking cancelled successfully!', 'success');
      
      // CRITICAL: Hard reload immediately
      setTimeout(() => {
        console.log(`[CANCEL] Executing location.reload()`);
        location.reload();  // Force fresh page from server
      }, 500);
    } else {
      throw new Error(data.message || 'Cancellation failed');
    }
  })
  .catch(error => {
    console.error(`[CANCEL] ERROR:`, error.message);
    button.disabled = false;
    button.textContent = 'Cancel';
    showMessage(`❌ ${error.message}`, 'error');
  });
}

// ─── CSRF Token Helper ──────────────────────────────
function getCsrfToken() {
  const csrfTokenElement = document.querySelector('[name=csrfmiddlewaretoken]');
  if (csrfTokenElement) {
    return csrfTokenElement.value;
  }
  
  // Alternative: get from cookie
  const cookies = document.cookie.split(';');
  for (let cookie of cookies) {
    const [name, value] = cookie.trim().split('=');
    if (name === 'csrftoken') {
      return decodeURIComponent(value);
    }
  }
  
  return '';
}

// ─── Message Display Helper ─────────────────────────
function showMessage(message, type = 'info') {
  const container = document.querySelector('.messages-container');
  if (!container) return;

  const messageEl = document.createElement('div');
  messageEl.className = `message message-${type}`;
  messageEl.innerHTML = `
    ${message}
    <button class="msg-close" onclick="this.parentElement.remove()">×</button>
  `;

  container.appendChild(messageEl);

  // Auto-dismiss after 5 seconds
  setTimeout(() => {
    messageEl.remove();
  }, 5000);
}

// ─── Initialize all components ──────────────────────
document.addEventListener('DOMContentLoaded', () => {
  initUserDropdown();
  initCancelBooking();
});