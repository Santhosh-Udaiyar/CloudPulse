/**
 * CloudPulse Settings: AWS Connection & Alert Threshold Management
 */

document.addEventListener('DOMContentLoaded', async () => {
  requireAuth();
  setupUserProfileUI();

  await loadAccountStatus();
  await loadThresholds();

  // Setup form event listeners
  const awsForm = document.getElementById('aws-connect-form');
  if (awsForm) {
    awsForm.addEventListener('submit', handleSaveAwsAccount);
  }

  const testBtn = document.getElementById('btn-test-connection');
  if (testBtn) {
    testBtn.addEventListener('click', handleTestConnection);
  }

  const demoBtn = document.getElementById('btn-fill-demo');
  if (demoBtn) {
    demoBtn.addEventListener('click', fillDemoCredentials);
  }

  const disconnectBtn = document.getElementById('btn-disconnect-aws');
  if (disconnectBtn) {
    disconnectBtn.addEventListener('click', handleDisconnectAws);
  }

  const thresholdForm = document.getElementById('threshold-create-form');
  if (thresholdForm) {
    thresholdForm.addEventListener('submit', handleCreateThreshold);
  }

  const clearAlertsBtn = document.getElementById('btn-clear-alerts');
  if (clearAlertsBtn) {
    clearAlertsBtn.addEventListener('click', handleClearAlerts);
  }
});

async function loadAccountStatus() {
  try {
    const data = await api.get('/aws-account');
    const statusContainer = document.getElementById('current-account-status');
    const disconnectBtn = document.getElementById('btn-disconnect-aws');

    if (data.connected && data.account) {
      const acc = data.account;
      if (statusContainer) {
        statusContainer.innerHTML = `
          <div class="alert-banner banner-success" style="margin-bottom:0;">
            <div style="flex:1;">
              <strong>Connected:</strong> ${escapeHtml(acc.account_name)} (${escapeHtml(acc.region)})<br>
              <span style="font-size:0.8rem; color:var(--text-secondary);">
                Key: <code>${escapeHtml(acc.key_hint)}</code> | Status: ${escapeHtml(acc.last_poll_status || 'Pending')}
              </span>
            </div>
          </div>
        `;
      }
      if (disconnectBtn) disconnectBtn.style.display = 'inline-flex';
    } else {
      if (statusContainer) {
        statusContainer.innerHTML = `
          <div class="alert-banner banner-warning" style="margin-bottom:0;">
            No AWS account currently connected. Provide read-only IAM credentials below.
          </div>
        `;
      }
      if (disconnectBtn) disconnectBtn.style.display = 'none';
    }
  } catch (error) {
    console.error('Failed to load AWS account status:', error);
  }
}

function fillDemoCredentials() {
  document.getElementById('aws_account_name').value = 'Evaluation Demo Sandbox';
  document.getElementById('aws_region').value = 'us-east-1';
  document.getElementById('aws_access_key').value = 'DEMO_AKIAIOSFODNN7EXAMPLE';
  document.getElementById('aws_secret_key').value = 'DEMO_wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY';
  showToast('Filled sandbox demo credentials! Click "Connect & Save".', 'info');
}

async function handleTestConnection(e) {
  e.preventDefault();
  const testBtn = document.getElementById('btn-test-connection');
  const accessKey = document.getElementById('aws_access_key').value.trim();
  const secretKey = document.getElementById('aws_secret_key').value.trim();
  const region = document.getElementById('aws_region').value.trim();

  testBtn.disabled = true;
  testBtn.textContent = 'Testing...';

  try {
    const payload = accessKey && secretKey ? { access_key: accessKey, secret_key: secretKey, region } : {};
    const res = await api.post('/aws-account/test', payload);
    showToast(`✅ ${res.message}`, 'success');
  } catch (error) {
    showToast(`❌ ${error.message || 'Connection test failed'}`, 'error');
  } finally {
    testBtn.disabled = false;
    testBtn.textContent = 'Test Credentials';
  }
}

async function handleSaveAwsAccount(e) {
  e.preventDefault();
  const submitBtn = document.getElementById('btn-save-aws');
  submitBtn.disabled = true;
  submitBtn.textContent = 'Connecting...';

  const account_name = document.getElementById('aws_account_name').value.trim();
  const region = document.getElementById('aws_region').value.trim();
  const access_key = document.getElementById('aws_access_key').value.trim();
  const secret_key = document.getElementById('aws_secret_key').value.trim();

  try {
    const res = await api.post('/aws-account', {
      account_name,
      region,
      access_key,
      secret_key
    });

    showToast('AWS Credentials connected and encrypted successfully!', 'success');
    
    // Clear secret input for security
    document.getElementById('aws_secret_key').value = '';
    
    await loadAccountStatus();

    // Trigger initial poll
    showToast('Triggering initial resource poll...', 'info');
    await api.post('/usage/refresh').catch(() => {});
    showToast('Initial telemetry captured! You can view the dashboard.', 'success');

  } catch (error) {
    showToast(error.message || 'Failed to save AWS credentials', 'error');
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = 'Connect & Save Credentials';
  }
}

async function handleDisconnectAws() {
  if (!confirm('Are you sure you want to disconnect your AWS account credentials?')) {
    return;
  }

  try {
    await api.delete('/aws-account');
    showToast('AWS Account disconnected successfully', 'success');
    await loadAccountStatus();
  } catch (error) {
    showToast(error.message || 'Failed to disconnect account', 'error');
  }
}

async function loadThresholds() {
  try {
    const data = await api.get('/thresholds');
    const thresholds = data.thresholds || [];
    const tbody = document.getElementById('thresholds-table-body');
    if (!tbody) return;

    if (thresholds.length === 0) {
      tbody.innerHTML = `<tr><td colspan="5" style="text-align:center; color: var(--text-muted); padding: 1.5rem;">No active alert thresholds configured</td></tr>`;
      return;
    }

    const metricLabels = {
      'cost_monthly': 'Monthly Est. Cost ($)',
      'cost_hourly': 'Hourly Est. Cost ($)',
      'ec2_running_count': 'Running EC2 Count',
      's3_storage_gb': 'S3 Storage (GB)',
      'lambda_count': 'Lambda Functions'
    };

    tbody.innerHTML = thresholds.map(t => `
      <tr>
        <td><strong>${escapeHtml(metricLabels[t.metric_type] || t.metric_type)}</strong></td>
        <td><code>${t.operator === 'gte' ? '≥ (greater or equal)' : '> (greater than)'}</code></td>
        <td><span style="font-weight:600; color:var(--text-primary);">${t.threshold_value}</span></td>
        <td style="font-size:0.85rem; color:var(--text-secondary);">${escapeHtml(t.notification_email || 'Default Email')}</td>
        <td>
          <button class="btn btn-sm ${t.is_active ? 'btn-secondary' : 'btn-primary'}" onclick="toggleThreshold(${t.id})">
            ${t.is_active ? 'Disable' : 'Enable'}
          </button>
          <button class="btn btn-sm btn-danger" onclick="deleteThreshold(${t.id})">
            Delete
          </button>
        </td>
      </tr>
    `).join('');
  } catch (error) {
    console.error('Failed to load thresholds:', error);
  }
}

async function handleCreateThreshold(e) {
  e.preventDefault();
  const metric_type = document.getElementById('th_metric_type').value;
  const operator = document.getElementById('th_operator').value;
  const threshold_value = parseFloat(document.getElementById('th_value').value);
  const notification_email = document.getElementById('th_email').value.trim();

  if (isNaN(threshold_value)) {
    showToast('Please enter a valid numeric threshold value', 'error');
    return;
  }

  try {
    await api.post('/thresholds', {
      metric_type,
      operator,
      threshold_value,
      notification_email
    });

    showToast('Alert threshold created successfully!', 'success');
    document.getElementById('th_value').value = '';
    await loadThresholds();
  } catch (error) {
    showToast(error.message || 'Failed to create threshold', 'error');
  }
}

window.toggleThreshold = async function(id) {
  try {
    await api.patch(`/thresholds/${id}/toggle`);
    showToast('Threshold status updated', 'success');
    await loadThresholds();
  } catch (error) {
    showToast(error.message || 'Failed to toggle threshold', 'error');
  }
};

window.deleteThreshold = async function(id) {
  if (!confirm('Are you sure you want to remove this alert threshold?')) {
    return;
  }
  try {
    await api.delete(`/thresholds/${id}`);
    showToast('Threshold deleted', 'success');
    await loadThresholds();
  } catch (error) {
    showToast(error.message || 'Failed to delete threshold', 'error');
  }
};

async function handleClearAlerts() {
  if (!confirm('Are you sure you want to clear the alert history log?')) {
    return;
  }
  try {
    await api.delete('/alerts/clear');
    showToast('Alert history cleared', 'success');
  } catch (error) {
    showToast(error.message || 'Failed to clear alert history', 'error');
  }
}

function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
