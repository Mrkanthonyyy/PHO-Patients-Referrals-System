// You can add any JavaScript functionality needed for this page here

// Example: Confirmation for cancel referral action
document.addEventListener('DOMContentLoaded', function() {
  // Add confirmation to cancel buttons
  const cancelButtons = document.querySelectorAll('.btn-outline-danger');
  
  cancelButtons.forEach(button => {
    button.addEventListener('click', function(e) {
      if (!confirm('Are you sure you want to cancel this referral?')) {
        e.preventDefault();
      }
    });
  });
  
  // Add any other page-specific JavaScript here
});