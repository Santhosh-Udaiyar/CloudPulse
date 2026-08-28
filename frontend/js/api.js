/**
 * CloudPulse Centralized API Client & Utilities
 */

const API_BASE = '/api';

// Toast Notification System
function showToast(message, type = 'info') {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    document.body.appendChild(container);
  }

  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  
  let icon = 'ℹ️';
  if (type === 'success') icon = '✅';
  if (type === 'error') icon = '⚠️';

  toast.innerHTML = `
    <span>${icon}</span>
    <div style="flex:1;">${message}</div>
  `;

  container.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(50px)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

// HTTP Client wrapper
async function apiRequest(endpoint, method = 'GET', body = null) {
  const token = localStorage.getItem('cloudpulse_token');
  
  const headers = {
    'Content-Type': 'application/json',
    'Accept': 'application/json'
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const options = {
    method,
    headers
  };

  if (body && (method === 'POST' || method === 'PUT' || method === 'PATCH')) {
    options.body = JSON.stringify(body);
  }

  try {
    const response = await fetch(`${API_BASE}${endpoint}`, options);
    const data = await response.json().catch(() => ({}));

    if (response.status === 401) {
      // Token expired or invalid
      localStorage.removeItem('cloudpulse_token');
      localStorage.removeItem('cloudpulse_user');
      if (!window.location.pathname.endsWith('login.html') && !window.location.pathname.endsWith('register.html') && !window.location.pathname.endsWith('index.html')) {
        showToast('Session expired. Redirecting to login...', 'error');
        setTimeout(() => {
          window.location.href = '/login.html';
        }, 1200);
      }
      throw new Error(data.error || 'Authentication required');
    }

    if (!response.ok) {
      throw new Error(data.error || `HTTP error! status: ${response.status}`);
    }

    return data;
  } catch (error) {
    console.error(`API Error [${method} ${endpoint}]:`, error);
    throw error;
  }
}

const api = {
  get: (url) => apiRequest(url, 'GET'),
  post: (url, data) => apiRequest(url, 'POST', data),
  put: (url, data) => apiRequest(url, 'PUT', data),
  patch: (url, data) => apiRequest(url, 'PATCH', data),
  delete: (url) => apiRequest(url, 'DELETE')
};
