/**
 * CloudPulse Authentication & Session Management
 */

function getCurrentUser() {
  const userStr = localStorage.getItem('cloudpulse_user');
  if (!userStr) return null;
  try {
    return JSON.parse(userStr);
  } catch (e) {
    return null;
  }
}

function isAuthenticated() {
  return !!localStorage.getItem('cloudpulse_token');
}

function requireAuth() {
  if (!isAuthenticated()) {
    window.location.href = '/login.html';
  }
}

function redirectIfAuthenticated() {
  if (isAuthenticated()) {
    window.location.href = '/dashboard.html';
  }
}

function logout() {
  localStorage.removeItem('cloudpulse_token');
  localStorage.removeItem('cloudpulse_user');
  showToast('Logged out successfully', 'info');
  setTimeout(() => {
    window.location.href = '/login.html';
  }, 500);
}

function setupUserProfileUI() {
  const user = getCurrentUser();
  if (!user) return;

  const nameEl = document.getElementById('user-display-name');
  const emailEl = document.getElementById('user-display-email');
  const avatarEl = document.getElementById('user-avatar-initials');

  if (nameEl) nameEl.textContent = user.username || 'Cloud Admin';
  if (emailEl) emailEl.textContent = user.email || '';
  if (avatarEl) {
    const initial = (user.username || 'C').charAt(0).toUpperCase();
    avatarEl.textContent = initial;
  }

  const logoutBtn = document.getElementById('btn-logout');
  if (logoutBtn) {
    logoutBtn.addEventListener('click', (e) => {
      e.preventDefault();
      logout();
    });
  }
}

// Auto-populate user UI when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
  setupUserProfileUI();
});
