/**
 * CloudPulse Dashboard Logic & Chart.js Visualizations
 */

let usageTrendChart = null;
let costTrendChart = null;
let costBreakdownChart = null;

// Initialize Dashboard
document.addEventListener('DOMContentLoaded', async () => {
  requireAuth();
  setupUserProfileUI();

  await loadDashboardData();

  // Setup refresh button
  const refreshBtn = document.getElementById('btn-refresh-now');
  if (refreshBtn) {
    refreshBtn.addEventListener('click', handleManualRefresh);
  }

  // Setup range selector
  const rangeSelector = document.getElementById('chart-range-select');
  if (rangeSelector) {
    rangeSelector.addEventListener('change', (e) => {
      loadSnapshotsAndRenderCharts(e.target.value);
    });
  }
});

async function loadDashboardData() {
  try {
    const summaryData = await api.get('/usage/summary');
    renderSummaryCards(summaryData);
    
    if (summaryData.connected) {
      await loadSnapshotsAndRenderCharts('7d');
      await loadRecentAlerts();
    } else {
      showNotConnectedBanner();
    }
  } catch (error) {
    console.error('Failed to load dashboard data:', error);
    showToast(error.message || 'Error loading dashboard telemetry', 'error');
  }
}

function showNotConnectedBanner() {
  const container = document.getElementById('dashboard-view');
  if (!container) return;

  const banner = document.getElementById('no-account-banner');
  if (banner) {
    banner.style.display = 'flex';
  }
}

function renderSummaryCards(data) {
  const banner = document.getElementById('no-account-banner');
  if (banner) {
    banner.style.display = data.connected ? 'none' : 'flex';
  }

  const snapshot = data.latest_snapshot;
  const account = data.account;

  // Account & Connection status
  const accNameEl = document.getElementById('active-account-name');
  const lastPolledEl = document.getElementById('last-polled-time');
  const statusBadge = document.getElementById('account-status-badge');

  if (account) {
    if (accNameEl) accNameEl.textContent = `${account.account_name} (${account.region})`;
    if (lastPolledEl) {
      const time = account.last_polled_at ? new Date(account.last_polled_at).toLocaleTimeString() : 'Never';
      lastPolledEl.textContent = `Last polled: ${time}`;
    }
    if (statusBadge) {
      if (account.last_poll_status === 'DEMO') {
        statusBadge.className = 'metric-badge badge-amber';
        statusBadge.textContent = 'Demo Mode';
      } else if (account.last_poll_status === 'SUCCESS') {
        statusBadge.className = 'metric-badge badge-green';
        statusBadge.textContent = 'Active (Live)';
      } else {
        statusBadge.className = 'metric-badge badge-blue';
        statusBadge.textContent = 'Connected';
      }
    }
  }

  if (!snapshot) {
    return;
  }

  // EC2 Card
  const ec2CountEl = document.getElementById('metric-ec2-count');
  const ec2TotalEl = document.getElementById('metric-ec2-total');
  if (ec2CountEl) ec2CountEl.textContent = snapshot.ec2.running_count;
  if (ec2TotalEl) ec2TotalEl.textContent = `${snapshot.ec2.total_count} total instances`;

  // S3 Card
  const s3GbEl = document.getElementById('metric-s3-gb');
  const s3BucketsEl = document.getElementById('metric-s3-buckets');
  if (s3GbEl) s3GbEl.textContent = `${snapshot.s3.total_size_gb.toFixed(2)} GB`;
  if (s3BucketsEl) s3BucketsEl.textContent = `${snapshot.s3.bucket_count} buckets`;

  // Lambda Card
  const lambdaCountEl = document.getElementById('metric-lambda-count');
  const lambdaInvocationsEl = document.getElementById('metric-lambda-invocations');
  if (lambdaCountEl) lambdaCountEl.textContent = snapshot.lambda.function_count;
  if (lambdaInvocationsEl) lambdaInvocationsEl.textContent = `~${snapshot.lambda.invocations_estimate.toLocaleString()} invocations`;

  // Cost Card
  const costMonthlyEl = document.getElementById('metric-cost-monthly');
  const costHourlyEl = document.getElementById('metric-cost-hourly');
  if (costMonthlyEl) costMonthlyEl.textContent = `$${snapshot.cost_estimate.monthly.toFixed(2)}`;
  if (costHourlyEl) costHourlyEl.textContent = `~$${snapshot.cost_estimate.hourly.toFixed(4)} / hour`;

  // Render EC2 instance details table
  renderInstancesTable(snapshot.ec2.instances || []);
}

function renderInstancesTable(instances) {
  const tbody = document.getElementById('instances-table-body');
  if (!tbody) return;

  if (!instances || instances.length === 0) {
    tbody.innerHTML = `<tr><td colspan="4" style="text-align:center; color: var(--text-muted); padding: 1.5rem;">No EC2 instances detected</td></tr>`;
    return;
  }

  tbody.innerHTML = instances.map(inst => `
    <tr>
      <td>
        <div style="font-weight:600; color:var(--text-primary);">${escapeHtml(inst.name || inst.id)}</div>
        <div style="font-size:0.75rem; color:var(--text-muted);">${escapeHtml(inst.id)}</div>
      </td>
      <td>
        <span class="metric-badge ${inst.state === 'running' ? 'badge-green' : 'badge-amber'}">
          ${escapeHtml(inst.state)}
        </span>
      </td>
      <td><code>${escapeHtml(inst.instance_type)}</code></td>
      <td style="color:var(--text-secondary); font-size:0.8rem;">
        ${inst.launch_time ? new Date(inst.launch_time).toLocaleDateString() : 'N/A'}
      </td>
    </tr>
  `).join('');
}

async function loadSnapshotsAndRenderCharts(range = '7d') {
  try {
    const data = await api.get(`/usage/snapshots?range=${range}`);
    const snapshots = data.snapshots || [];
    renderUsageCharts(snapshots);
  } catch (error) {
    console.error('Error fetching snapshots:', error);
  }
}

function renderUsageCharts(snapshots) {
  if (!snapshots || snapshots.length === 0) {
    return;
  }

  const labels = snapshots.map(s => {
    const d = new Date(s.timestamp);
    return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`;
  });

  const ec2Data = snapshots.map(s => s.ec2.running_count);
  const s3Data = snapshots.map(s => s.s3.total_size_gb);
  const lambdaData = snapshots.map(s => s.lambda.function_count);
  const costMonthlyData = snapshots.map(s => s.cost_estimate.monthly);

  // 1. Usage Trends Line Chart
  const usageCtx = document.getElementById('usageTrendChart')?.getContext('2d');
  if (usageCtx) {
    if (usageTrendChart) usageTrendChart.destroy();

    usageTrendChart = new Chart(usageCtx, {
      type: 'line',
      data: {
        labels: labels,
        datasets: [
          {
            label: 'Running EC2',
            data: ec2Data,
            borderColor: '#6366f1',
            backgroundColor: 'rgba(99, 102, 241, 0.1)',
            tension: 0.3,
            fill: true,
            yAxisID: 'y'
          },
          {
            label: 'S3 Storage (GB)',
            data: s3Data,
            borderColor: '#06b6d4',
            backgroundColor: 'rgba(6, 182, 212, 0.1)',
            tension: 0.3,
            fill: true,
            yAxisID: 'y'
          },
          {
            label: 'Lambda Functions',
            data: lambdaData,
            borderColor: '#10b981',
            backgroundColor: 'rgba(16, 185, 129, 0.1)',
            tension: 0.3,
            fill: false,
            yAxisID: 'y'
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: {
          mode: 'index',
          intersect: false
        },
        plugins: {
          legend: {
            position: 'top',
            labels: { color: '#94a3b8', boxWidth: 12 }
          },
          tooltip: {
            backgroundColor: '#111726',
            borderColor: 'rgba(255, 255, 255, 0.1)',
            borderWidth: 1
          }
        },
        scales: {
          x: {
            grid: { color: 'rgba(255, 255, 255, 0.05)' },
            ticks: { color: '#64748b' }
          },
          y: {
            beginAtZero: true,
            grid: { color: 'rgba(255, 255, 255, 0.05)' },
            ticks: { color: '#64748b' }
          }
        }
      }
    });
  }

  // 2. Cost Trend Chart
  const costCtx = document.getElementById('costTrendChart')?.getContext('2d');
  if (costCtx) {
    if (costTrendChart) costTrendChart.destroy();

    costTrendChart = new Chart(costCtx, {
      type: 'line',
      data: {
        labels: labels,
        datasets: [{
          label: 'Estimated Cost ($/mo)',
          data: costMonthlyData,
          borderColor: '#8b5cf6',
          backgroundColor: 'rgba(139, 92, 246, 0.15)',
          fill: true,
          tension: 0.3
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (context) => `Est. Monthly: $${Number(context.raw).toFixed(2)}`
            }
          }
        },
        scales: {
          x: {
            grid: { color: 'rgba(255, 255, 255, 0.05)' },
            ticks: { color: '#64748b' }
          },
          y: {
            beginAtZero: true,
            grid: { color: 'rgba(255, 255, 255, 0.05)' },
            ticks: {
              color: '#64748b',
              callback: (val) => `$${val}`
            }
          }
        }
      }
    });
  }

  // 3. Cost Breakdown Doughnut
  const latest = snapshots[snapshots.length - 1];
  const breakdownCtx = document.getElementById('costBreakdownChart')?.getContext('2d');
  if (breakdownCtx && latest) {
    if (costBreakdownChart) costBreakdownChart.destroy();

    const ec2Cost = (latest.ec2.running_count * 0.02 * 730);
    const s3Cost = (latest.s3.total_size_gb * 0.023);
    const lambdaCost = ((latest.lambda.invocations_estimate / 1000000) * 0.20);

    costBreakdownChart = new Chart(breakdownCtx, {
      type: 'doughnut',
      data: {
        labels: ['EC2 Compute', 'S3 Storage', 'Lambda Serverless'],
        datasets: [{
          data: [
            Math.max(ec2Cost, 0.1),
            Math.max(s3Cost, 0.05),
            Math.max(lambdaCost, 0.05)
          ],
          backgroundColor: ['#6366f1', '#06b6d4', '#10b981'],
          borderWidth: 0
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: 'bottom',
            labels: { color: '#94a3b8', boxWidth: 10 }
          }
        },
        cutout: '70%'
      }
    });
  }
}

async function loadRecentAlerts() {
  try {
    const data = await api.get('/alerts?limit=10');
    const alerts = data.alerts || [];
    const tbody = document.getElementById('alerts-table-body');
    if (!tbody) return;

    if (alerts.length === 0) {
      tbody.innerHTML = `<tr><td colspan="4" style="text-align:center; color: var(--text-muted); padding: 1.5rem;">No threshold breach alerts logged</td></tr>`;
      return;
    }

    tbody.innerHTML = alerts.map(a => `
      <tr>
        <td><span class="metric-badge badge-rose">🚨 Breached</span></td>
        <td><code>${escapeHtml(a.metric_type)}</code></td>
        <td>
          <span style="font-weight:600; color:#fb7185;">${a.observed_value}</span> 
          <span style="color:var(--text-muted); font-size:0.8rem;">(limit: ${a.threshold_value})</span>
        </td>
        <td style="color:var(--text-secondary); font-size:0.8rem;">
          ${new Date(a.sent_at).toLocaleString()}
        </td>
      </tr>
    `).join('');
  } catch (error) {
    console.error('Error loading alerts:', error);
  }
}

async function handleManualRefresh() {
  const refreshBtn = document.getElementById('btn-refresh-now');
  const icon = refreshBtn?.querySelector('svg');

  if (refreshBtn) refreshBtn.disabled = true;
  if (icon) icon.classList.add('spin');

  try {
    showToast('Polling AWS APIs in background...', 'info');
    const response = await api.post('/usage/refresh');
    showToast('Telemetry refreshed successfully!', 'success');
    
    // Reload full dashboard views
    await loadDashboardData();
  } catch (error) {
    showToast(error.message || 'Polling failed. Check AWS credentials.', 'error');
  } finally {
    if (refreshBtn) refreshBtn.disabled = false;
    if (icon) icon.classList.remove('spin');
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
