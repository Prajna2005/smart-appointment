// Smart Appointment JS
console.log('Smart Appointment JS loaded');

// Initialize date pickers
document.addEventListener('DOMContentLoaded', function() {
  const checkinInput = document.getElementById('checkin');
  const checkoutInput = document.getElementById('checkout');

  if (checkinInput && checkoutInput) {
    // Set minimum date to today
    const today = new Date().toISOString().split('T')[0];
    checkinInput.min = today;
    checkoutInput.min = today;

    // Update checkout min date when checkin changes
    checkinInput.addEventListener('change', function() {
      checkoutInput.min = this.value;
      if (checkoutInput.value && checkoutInput.value < this.value) {
        checkoutInput.value = this.value;
      }
    });
  }

  // Add staggered animation delays to doctor cards
  const doctorCards = document.querySelectorAll('.doctor-card');
  doctorCards.forEach((card, index) => {
    card.style.animationDelay = `${index * 0.1}s`;
  });
});
