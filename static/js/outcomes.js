/**
 * Outcomes & Performance KPIs Dashboard Controller
 * Loads /api/routing/outcomes/ and renders Travel Time, Energy Efficiency,
 * Congestion, and Traffic Flow KPIs, Chart.js graphs, and mission breakdown.
 */
document.addEventListener('DOMContentLoaded', () => {
    'use strict';

    let comparisonChart = null;
    let trendChart = null;
    let latestData = null;

    function esc(str) {
        const div = document.createElement('div');
        div.textContent = str == null ? '' : String(str);
        return div.innerHTML;
    }

    function setText(id, val) {
        const el = document.getElementById(id);
        if (el) el.textContent = val;
    }

    function renderKPIs(data) {
        const tt = data.travel_time || {};
        const en = data.energy_efficiency || {};
        const cg = data.congestion || {};
        const fl = data.flow || {};

        setText('out-tt-saved-pct', `${tt.reduction_pct || 0}% faster`);
        setText('out-tt-detail', `AI Avg: ${tt.optimized_avg_s || 0}s vs Baseline: ${tt.baseline_avg_s || 0}s`);
        setText('out-tt-saved-sec', `${tt.avg_saved_s || 0}s average time saved`);

        setText('out-energy-pct', `+${en.efficiency_gain_pct || 0}%`);
        setText('out-energy-kwh', `${(en.total_energy_saved_kwh || 0).toFixed(3)} kWh total saved`);
        setText('out-energy-co2', `${en.total_fuel_saved_ml || 0} mL fuel • ${en.total_co2_reduced_g || 0} g CO₂ reduced`);

        setText('out-cong-red-pct', `-${cg.reduction_pct || 0}%`);
        setText('out-cong-detail', `Mitigated: ${cg.mitigated_avg_pct || 0}% vs Base: ${cg.baseline_avg_pct || 0}%`);
        setText('out-cong-delay', `${cg.total_delay_prevented_s || 0}s queue delay prevented`);

        setText('out-flow-speed', `${fl.optimized_speed_kmh || 0} km/h`);
        setText('out-flow-tp', `${fl.optimized_throughput_veh_hr || 0} veh/hr (Base: ${fl.baseline_throughput_veh_hr || 0})`);
        setText('out-flow-gain', `+${fl.flow_improvement_pct || 0}% speed recovery`);

        setText('out-telemetry-count', `${data.telemetry_samples || 0} telemetry samples`);
        setText('out-mission-count', `${data.missions_evaluated || 0} evaluated dispatch${data.missions_evaluated === 1 ? '' : 'es'}`);

        const headlineEl = document.getElementById('out-impact-headline');
        if (headlineEl) {
            if (data.has_missions) {
                headlineEl.innerHTML =
                    `AI + Green Corridors achieved <strong class="text-cyan">${tt.reduction_pct || 0}% faster</strong> response, ` +
                    `<strong class="text-corridor">+${en.efficiency_gain_pct || 0}% energy efficiency</strong> (${en.total_co2_reduced_g || 0}g CO₂ saved), ` +
                    `<strong class="text-warning">${cg.reduction_pct || 0}% lower congestion</strong>, and ` +
                    `<strong style="color:var(--success);">+${fl.flow_improvement_pct || 0}% traffic flow</strong> across ${data.missions_evaluated} missions.`;
            } else {
                headlineEl.textContent = 'System ready — dispatch an ambulance from Live Map or Dispatch Center to measure live gains.';
            }
        }
    }

    async function loadPolicyStatus() {
        const badge = document.getElementById('out-rl-badge');
        if (!badge) return;
        try {
            const res = await fetch('/api/intelligence/pipeline/telemetry/');
            if (!res.ok) return;
            const t = await res.json();
            const intel = t.intelligence || {};
            if (intel.rl_model_trained) {
                badge.innerHTML = `<i class="fa-solid fa-microchip"></i> ${esc(intel.active_model || 'PPO Policy Active')}`;
                badge.style.color = 'var(--corridor-green)';
                badge.style.borderColor = 'rgba(118,255,3,0.4)';
            } else {
                badge.innerHTML = `<i class="fa-solid fa-microchip"></i> PPO Heuristic Mode`;
            }
        } catch (err) {}
    }

    function getCsrfToken() {
        const input = document.querySelector('[name=csrfmiddlewaretoken]');
        if (input && input.value) return input.value;
        const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        return match ? decodeURIComponent(match[1]) : '';
    }

    function renderComparisonChart(data) {
        const canvas = document.getElementById('out-comparison-chart');
        if (!canvas || typeof Chart === 'undefined') return;
        const tt = data.travel_time || {};
        const en = data.energy_efficiency || {};
        const cg = data.congestion || {};
        const fl = data.flow || {};

        const hasMissions = Boolean(data.has_missions);
        const ttOptIdx = hasMissions && tt.baseline_avg_s > 0
            ? Math.round((tt.optimized_avg_s / tt.baseline_avg_s) * 100)
            : 100;
        const enOptIdx = hasMissions
            ? Math.max(0, Math.round(100 - (en.efficiency_gain_pct || 0)))
            : 100;
        const cgBase = cg.baseline_avg_pct || 0;
        const cgOpt = cg.mitigated_avg_pct || 0;
        const flowGainIdx = hasMissions ? Math.round(100 + (fl.flow_improvement_pct || 0)) : 100;

        if (comparisonChart) comparisonChart.destroy();
        comparisonChart = new Chart(canvas.getContext('2d'), {
            type: 'bar',
            data: {
                labels: ['Travel Time Index (%)', 'Energy Use Index (%)', 'Congestion (%)', 'Flow Velocity Index (%)'],
                datasets: [
                    {
                        label: 'Uncoordinated Baseline',
                        data: [hasMissions ? 100 : 0, hasMissions ? 100 : 0, cgBase, hasMissions ? 100 : 0],
                        backgroundColor: 'rgba(255, 71, 87, 0.55)',
                        borderColor: 'rgba(255, 71, 87, 0.9)',
                        borderWidth: 1,
                        borderRadius: 5,
                    },
                    {
                        label: 'EVRS AI + Green Corridor',
                        data: [hasMissions ? ttOptIdx : 0, hasMissions ? enOptIdx : 0, cgOpt, hasMissions ? flowGainIdx : 0],
                        backgroundColor: 'rgba(0, 229, 255, 0.65)',
                        borderColor: 'rgba(0, 229, 255, 1)',
                        borderWidth: 1,
                        borderRadius: 5,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { ticks: { color: '#a4b0be', font: { size: 11 } }, grid: { display: false } },
                    y: { beginAtZero: true, ticks: { color: '#a4b0be', font: { size: 11 } }, grid: { color: 'rgba(255,255,255,0.06)' } },
                },
                plugins: {
                    legend: { labels: { color: '#f1f2f6', boxWidth: 12, font: { size: 11 } } },
                },
            },
        });
    }

    function renderTrendChart(data) {
        const canvas = document.getElementById('out-trend-chart');
        if (!canvas || typeof Chart === 'undefined') return;
        const series = Array.isArray(data.step_series) ? data.step_series : [];

        const labels = series.length ? series.map((p, i) => `S${p.step || i + 1}`) : ['No Data'];
        const speedData = series.length ? series.map(p => p.speed_kmh) : [0];
        const congData = series.length ? series.map(p => p.congestion_pct) : [0];

        if (trendChart) trendChart.destroy();
        trendChart = new Chart(canvas.getContext('2d'), {
            type: 'line',
            data: {
                labels,
                datasets: [
                    {
                        label: 'Vehicle Flow Speed (km/h)',
                        data: speedData,
                        borderColor: '#00e5ff',
                        backgroundColor: 'rgba(0, 229, 255, 0.14)',
                        tension: 0.35,
                        fill: true,
                    },
                    {
                        label: 'Congestion Level (%)',
                        data: congData,
                        borderColor: '#ffa502',
                        backgroundColor: 'rgba(255, 165, 2, 0.1)',
                        tension: 0.35,
                        fill: true,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { ticks: { color: '#a4b0be', font: { size: 10 } }, grid: { display: false } },
                    y: { beginAtZero: true, ticks: { color: '#a4b0be', font: { size: 10 } }, grid: { color: 'rgba(255,255,255,0.06)' } },
                },
                plugins: {
                    legend: { labels: { color: '#f1f2f6', boxWidth: 12, font: { size: 11 } } },
                },
            },
        });
    }

    function renderMissionsTable(data) {
        const tbody = document.getElementById('out-missions-tbody');
        const missions = Array.isArray(data.missions) ? data.missions : [];
        if (!missions.length) {
            tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; padding:2rem; color:var(--text-muted);">No dispatches evaluated yet. Dispatch an ambulance from Live Map or Dispatch Center to populate outcomes.</td></tr>';
            return;
        }
        tbody.innerHTML = missions.map(m => {
            const tt = m.travel_time;
            const en = m.energy_efficiency;
            const cg = m.congestion;
            const fl = m.flow;
            return `<tr>
                <td>
                    <div style="font-weight:700; font-size:0.8rem;">${esc(m.vehicle_id)}</div>
                    <div class="text-muted" style="font-size:0.7rem;">${esc(m.emergency_type)} • ${esc(m.status)}</div>
                </td>
                <td>
                    <div style="font-size:0.78rem; font-weight:600;">${esc(m.hospital_name)}</div>
                    <div class="text-muted" style="font-size:0.7rem;">${esc(m.area_name)}</div>
                </td>
                <td>${m.distance_km} km</td>
                <td>
                    <span style="color:var(--ambulance-cyan); font-weight:700;">${tt.optimized_s}s</span>
                    <span class="text-muted" style="font-size:0.72rem;"> (Base ${tt.baseline_s}s, -${tt.reduction_pct}%)</span>
                </td>
                <td>
                    <span style="color:var(--corridor-green); font-weight:700;">+${en.efficiency_gain_pct}%</span>
                    <div class="text-muted" style="font-size:0.7rem;">${en.saved_kwh} kWh • ${en.co2_reduced_g}g CO₂</div>
                </td>
                <td>
                    <span style="color:var(--warning); font-weight:700;">${cg.mitigated_pct}%</span>
                    <span class="text-muted" style="font-size:0.72rem;"> (from ${cg.baseline_pct}%, -${cg.reduction_pct}%)</span>
                </td>
                <td>
                    <span style="color:var(--success); font-weight:700;">${fl.optimized_speed_kmh} km/h</span>
                    <div class="text-muted" style="font-size:0.7rem;">${fl.optimized_throughput_veh_hr} veh/hr (+${fl.flow_improvement_pct}%)</div>
                </td>
            </tr>`;
        }).join('');
    }

    async function loadOutcomes() {
        const area = document.getElementById('out-area-filter').value;
        const url = area ? `/api/routing/outcomes/?area=${encodeURIComponent(area)}` : '/api/routing/outcomes/';
        const res = await fetch(url);
        if (!res.ok) return;
        const data = await res.json();
        latestData = data;
        renderKPIs(data);
        renderComparisonChart(data);
        renderTrendChart(data);
        renderMissionsTable(data);
    }

    document.getElementById('out-area-filter').addEventListener('change', loadOutcomes);
    document.getElementById('out-refresh-btn').addEventListener('click', () => {
        loadOutcomes();
        loadPolicyStatus();
    });
    document.getElementById('out-export-csv-btn').addEventListener('click', () => {
        if (!latestData || !Array.isArray(latestData.missions)) return;
        const headers = [
            'vehicle_id', 'emergency_type', 'area_name', 'hospital_name', 'distance_km',
            'baseline_travel_time_s', 'optimized_travel_time_s', 'travel_time_saved_pct',
            'energy_saved_kwh', 'energy_efficiency_gain_pct', 'co2_reduced_g',
            'baseline_congestion_pct', 'mitigated_congestion_pct', 'congestion_reduction_pct',
            'baseline_flow_kmh', 'optimized_flow_kmh', 'optimized_throughput_veh_hr', 'flow_improvement_pct',
        ];
        const rows = latestData.missions.map(m => [
            m.vehicle_id, m.emergency_type, m.area_name, m.hospital_name, m.distance_km,
            m.travel_time.baseline_s, m.travel_time.optimized_s, m.travel_time.reduction_pct,
            m.energy_efficiency.saved_kwh, m.energy_efficiency.efficiency_gain_pct, m.energy_efficiency.co2_reduced_g,
            m.congestion.baseline_pct, m.congestion.mitigated_pct, m.congestion.reduction_pct,
            m.flow.baseline_speed_kmh, m.flow.optimized_speed_kmh, m.flow.optimized_throughput_veh_hr, m.flow.flow_improvement_pct,
        ].map(v => `"${String(v == null ? '' : v).replace(/"/g, '""')}"`).join(','));
        const csv = [headers.join(','), ...rows].join('\n');
        const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `evrs_outcome_report_${new Date().toISOString().slice(0, 10)}.csv`;
        a.click();
        URL.revokeObjectURL(url);
    });
    document.getElementById('out-export-btn').addEventListener('click', () => {
        if (!latestData) return;
        const blob = new Blob([JSON.stringify(latestData, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `evrs_outcome_report_${new Date().toISOString().slice(0, 10)}.json`;
        a.click();
        URL.revokeObjectURL(url);
    });
    document.getElementById('out-train-rl-btn').addEventListener('click', async () => {
        const btn = document.getElementById('out-train-rl-btn');
        const statusEl = document.getElementById('out-banner-status');
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Training PPO...';
        if (statusEl) statusEl.textContent = 'Training PPO neural routing policy (1024 timesteps)...';
        try {
            const res = await fetch('/api/intelligence/pipeline/train-rl/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCsrfToken() },
                body: JSON.stringify({ timesteps: 1024 }),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.error || 'Training failed');
            if (statusEl) {
                const imp = Number(data.improvement_over_baseline || 0);
                const sign = imp >= 0 ? '+' : '';
                statusEl.textContent = `Trained ${data.model_name} (${sign}${imp}% vs baseline)`;
                statusEl.style.color = 'var(--corridor-green)';
            }
            loadPolicyStatus();
        } catch (err) {
            if (statusEl) {
                statusEl.textContent = `Training error: ${err.message}`;
                statusEl.style.color = 'var(--severity-critical)';
            }
        } finally {
            btn.disabled = false;
            btn.innerHTML = '<i class="fa-solid fa-brain"></i> Train PPO Policy';
        }
    });

    try {
        const outBC = new BroadcastChannel('evrs-sim');
        outBC.onmessage = (ev) => {
            if (ev.data && (ev.data.type === 'dispatch' || ev.data.type === 'ev_arrived')) {
                setTimeout(loadOutcomes, 400);
            }
        };
    } catch (e) {}

    loadOutcomes();
    loadPolicyStatus();
    setInterval(loadOutcomes, 8000);
});
