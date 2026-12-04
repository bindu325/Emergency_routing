/**
 * Hospital Management Dashboard Controller
 * Connects UI cards, map markers, admissions table, capacity chart, and matcher to /api/hospitals/.
 */
document.addEventListener('DOMContentLoaded', () => {
    'use strict';

    const API_BASE = '/api/hospitals';
    let hospitals = [];
    let markersById = {};
    let capacityChart = null;
    let pickMode = false;

    /* ══════ CSRF & Fetch Helper ══════ */
    function getCsrfToken() {
        const input = document.querySelector('[name=csrfmiddlewaretoken]');
        if (input && input.value) return input.value;
        const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        return match ? decodeURIComponent(match[1]) : '';
    }

    async function apiRequest(url, options = {}) {
        const headers = Object.assign({ 'Content-Type': 'application/json' }, options.headers || {});
        if (options.method && options.method !== 'GET') {
            headers['X-CSRFToken'] = getCsrfToken();
        }
        const res = await fetch(url, Object.assign({}, options, { headers }));
        const text = await res.text();
        let data = null;
        try {
            data = text ? JSON.parse(text) : null;
        } catch (e) {
            data = { error: text || 'Unexpected response' };
        }
        if (!res.ok) {
            const msg = (data && (data.error || data.detail)) ||
                (data && typeof data === 'object' ? Object.values(data).flat().join(' ') : null) ||
                `Request failed (${res.status})`;
            throw new Error(msg);
        }
        return data;
    }

    /* ══════ Cross-Tab Broadcast Notifier ══════ */
    function notifyHospitalUpdate() {
        try {
            const bc = new BroadcastChannel('evrs-sim');
            bc.postMessage({ type: 'hospital_updated' });
            bc.close();
        } catch (e) {
            // BroadcastChannel unsupported
        }
    }

    /* ══════ Toast Notification ══════ */
    let toastTimer = null;
    function showToast(message, isError = false) {
        const el = document.getElementById('hm-toast');
        if (!el) return;
        el.textContent = message;
        el.style.borderColor = isError ? 'rgba(255,23,68,0.5)' : 'rgba(46,213,115,0.5)';
        el.style.color = isError ? '#ff6b81' : '#2ed573';
        el.style.display = 'block';
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => { el.style.display = 'none'; }, 3500);
    }

    /* ══════ Escape HTML Helper ══════ */
    function esc(str) {
        const div = document.createElement('div');
        div.textContent = str == null ? '' : String(str);
        return div.innerHTML;
    }

    /* ══════ Live Map Coverage Limits & Zones ══════ */
    const LIVE_MAP_BOUNDS = { minLat: 12.830, maxLat: 12.990, minLng: 77.575, maxLng: 77.770 };
    const AREA_ZONES = (window.EVRS_LOCATIONS) || {
        koramangala: { name: 'Koramangala', center: [12.9300, 77.6250], bounds: [[12.918, 77.608], [12.942, 77.642]] },
        indiranagar: { name: 'Indiranagar', center: [12.9784, 77.6408], bounds: [[12.968, 77.628], [12.990, 77.655]] },
        mg_road: { name: 'MG Road / Brigade Road', center: [12.9716, 77.6070], bounds: [[12.964, 77.594], [12.980, 77.618]] },
        whitefield: { name: 'Whitefield', center: [12.9698, 77.7500], bounds: [[12.955, 77.730], [12.990, 77.770]] },
        jayanagar: { name: 'Jayanagar', center: [12.9250, 77.5938], bounds: [[12.912, 77.575], [12.940, 77.610]] },
        electronic_city: { name: 'Electronic City', center: [12.8450, 77.6630], bounds: [[12.830, 77.648], [12.860, 77.680]] },
    };

    function isWithinLiveMap(lat, lng) {
        return lat >= LIVE_MAP_BOUNDS.minLat && lat <= LIVE_MAP_BOUNDS.maxLat &&
               lng >= LIVE_MAP_BOUNDS.minLng && lng <= LIVE_MAP_BOUNDS.maxLng;
    }

    /* ══════ Initialize Leaflet Map (Clamped to Live Map Limits) ══════ */
    const mapBounds = L.latLngBounds(
        [LIVE_MAP_BOUNDS.minLat - 0.015, LIVE_MAP_BOUNDS.minLng - 0.015],
        [LIVE_MAP_BOUNDS.maxLat + 0.015, LIVE_MAP_BOUNDS.maxLng + 0.015]
    );
    const map = L.map('hospital-map', {
        zoomControl: true,
        minZoom: 11,
        maxBounds: mapBounds,
        maxBoundsViscosity: 0.9,
    }).setView([12.920, 77.650], 11);
    L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}', {
        attribution: 'Tiles &copy; Esri',
        maxNativeZoom: 17,
        maxZoom: 19,
    }).addTo(map);

    // Draw Live Map zone coverage rectangles
    Object.values(AREA_ZONES).forEach(zone => {
        if (!zone.bounds) return;
        L.rectangle(zone.bounds, {
            color: '#00e5ff',
            weight: 1,
            opacity: 0.45,
            dashArray: '4,4',
            fillColor: '#00e5ff',
            fillOpacity: 0.05,
        }).addTo(map).bindTooltip(`Live Map Zone: ${zone.name}`, { sticky: true });
    });

    map.on('click', (e) => {
        if (!pickMode) return;
        const lat = e.latlng.lat;
        const lng = e.latlng.lng;
        if (!isWithinLiveMap(lat, lng)) {
            showToast('Please pick a point inside the Live Map coverage zones.', true);
            return;
        }
        document.getElementById('hm-field-lat').value = lat.toFixed(6);
        document.getElementById('hm-field-lng').value = lng.toFixed(6);
        showToast(`Picked coordinates: ${lat.toFixed(4)}, ${lng.toFixed(4)}`);
    });

    function markerColorFor(h) {
        if (!h.is_active) return '#78909c';
        if (!h.accepting_emergencies || h.available_beds <= 0) return '#ff1744';
        if (h.total_beds > 0 && h.available_beds / h.total_beds <= 0.15) return '#ffa502';
        return '#2ed573';
    }

    function renderMapMarkers(list) {
        Object.values(markersById).forEach(m => map.removeLayer(m));
        markersById = {};
        const bounds = [];

        list.forEach(h => {
            const bg = markerColorFor(h);
            const icon = L.divIcon({
                className: 'hospital-marker',
                html: `<div style="width:22px;height:22px;border-radius:5px;background:${bg};display:flex;align-items:center;justify-content:center;box-shadow:0 0 12px ${bg};border:2px solid rgba(255,255,255,0.9);font-size:11px;font-weight:900;color:white;">H</div>`,
                iconSize: [22, 22],
                iconAnchor: [11, 11],
            });
            const marker = L.marker([h.location_lat, h.location_lng], { icon })
                .addTo(map)
                .bindPopup(`
                    <div style="font-family:Inter,sans-serif;font-size:12px;min-width:190px;color:#f1f2f6;">
                        <strong style="color:#00e5ff;">🏥 ${esc(h.name)}</strong><br>
                        <span style="color:#a4b0be;">Status:</span> <b>${esc(h.status_label)}</b><br>
                        <span style="color:#a4b0be;">Beds:</span> ${h.available_beds}/${h.total_beds}<br>
                        <span style="color:#a4b0be;">ICU:</span> ${h.has_icu ? h.icu_beds_available + ' free' : 'None'}
                    </div>
                `);
            markersById[h.id] = marker;
            bounds.push([h.location_lat, h.location_lng]);
        });

        if (bounds.length > 0 && !map._userZoomed) {
            map.fitBounds(L.latLngBounds(bounds).pad(0.15), { maxZoom: 13 });
            map._userZoomed = true;
        }
    }

    /* ══════ Load Summary KPIs ══════ */
    async function loadSummary() {
        const area = document.getElementById('hm-area-filter').value;
        const url = area ? `${API_BASE}/summary/?area=${encodeURIComponent(area)}` : `${API_BASE}/summary/`;
        const s = await apiRequest(url);
        document.getElementById('kpi-total-hospitals').textContent = s.active_hospitals;
        document.getElementById('kpi-accepting-sub').textContent = `${s.accepting_hospitals} accepting emergencies`;
        document.getElementById('kpi-diverting-hospitals').textContent = s.diverting_hospitals;
        document.getElementById('kpi-full-sub').textContent = `${s.full_hospitals} full (0 beds)`;
        document.getElementById('kpi-available-beds').textContent = s.available_beds;
        document.getElementById('kpi-total-beds-sub').textContent = `of ${s.total_beds} total beds`;
        document.getElementById('kpi-occupancy-rate').textContent = `${s.occupancy_rate}%`;
        const occBar = document.getElementById('kpi-occupancy-bar');
        if (occBar) occBar.style.width = `${Math.min(100, s.occupancy_rate)}%`;
        document.getElementById('kpi-occupied-sub').textContent = `${s.occupied_beds} occupied`;
        document.getElementById('kpi-icu-beds').textContent = s.total_icu_available;
        document.getElementById('kpi-staff-sub').textContent = `${s.total_staff} ER staff on duty`;
        document.getElementById('kpi-active-admissions').textContent = s.active_admissions;
    }

    /* ══════ Load Hospitals & Render Cards ══════ */
    function buildQueryParams() {
        const params = new URLSearchParams();
        const search = document.getElementById('hm-search-input').value.trim();
        const areaVal = document.getElementById('hm-area-filter').value;
        const statusVal = document.getElementById('hm-status-filter').value;
        if (search) params.set('search', search);
        if (areaVal) params.set('area', areaVal);
        if (statusVal) params.set('status', statusVal);
        if (document.getElementById('hm-filter-icu').checked) params.set('has_icu', 'true');
        if (document.getElementById('hm-filter-trauma').checked) params.set('has_trauma', 'true');
        if (document.getElementById('hm-filter-burn').checked) params.set('has_burn', 'true');
        return params.toString();
    }

    async function loadHospitals() {
        const qs = buildQueryParams();
        const url = qs ? `${API_BASE}/?${qs}` : `${API_BASE}/`;
        hospitals = await apiRequest(url);
        document.getElementById('hm-result-count').textContent = `${hospitals.length} hospital${hospitals.length === 1 ? '' : 's'}`;
        renderCards(hospitals);
        renderMapMarkers(hospitals);
        renderCapacityChart(hospitals);
        populateAdmissionHospitalSelect();
    }

    function progressColor(h) {
        if (!h.is_active) return '#78909c';
        if (h.available_beds <= 0 || !h.accepting_emergencies) return '#ff1744';
        if (h.occupancy_rate >= 85) return '#ffa502';
        return '#2ed573';
    }

    function renderCards(list) {
        const grid = document.getElementById('hm-cards-grid');
        if (!list.length) {
            grid.innerHTML = `<div class="glass-card" style="grid-column:1/-1; text-align:center; padding:2rem; color:var(--text-muted);">
                No hospitals match the selected filters.
            </div>`;
            return;
        }

        grid.innerHTML = list.map(h => {
            const statusSlug = h.status_label.toLowerCase();
            const availPct = h.total_beds > 0 ? Math.round((h.available_beds / h.total_beds) * 100) : 0;
            const fillColor = progressColor(h);
            const cardClasses = [
                'glass-card hm-card',
                statusSlug === 'limited' ? 'status-limited' : '',
                statusSlug === 'full' ? 'status-full' : '',
                !h.accepting_emergencies ? 'is-diverting' : '',
                !h.is_active ? 'is-inactive' : '',
            ].filter(Boolean).join(' ');

            return `
            <div class="${cardClasses}" data-hospital-id="${h.id}">
                    <div class="hm-card-top">
                        <div>
                            <div class="hm-card-title" title="${esc(h.name)}">${esc(h.name)}</div>
                            <div class="hm-card-address" title="${esc(h.address || '')}">
                                <i class="fa-solid fa-location-dot"></i>
                                <span>${esc(h.address || `${h.location_lat.toFixed(4)}, ${h.location_lng.toFixed(4)}`)}</span>
                            </div>
                        </div>
                        <span class="hm-status-pill ${statusSlug}">${esc(h.status_label)}</span>
                    </div>

                    <div class="hm-tags-row">
                        ${h.area_name ? `<span class="hm-tag zone"><i class="fa-solid fa-map-pin"></i> ${esc(h.area_name)}</span>` : ''}
                        ${h.incoming_en_route > 0 ? `<span class="hm-tag" style="color:#00e5ff; border-color:rgba(0,229,255,0.4); background:rgba(0,229,255,0.12);"><i class="fa-solid fa-truck-medical"></i> ${h.incoming_en_route} en route</span>` : ''}
                        ${h.has_icu ? '<span class="hm-tag icu"><i class="fa-solid fa-heart-pulse"></i> ICU</span>' : ''}
                        ${h.has_trauma_center ? '<span class="hm-tag trauma"><i class="fa-solid fa-kit-medical"></i> Trauma</span>' : ''}
                        ${h.has_burn_unit ? '<span class="hm-tag burn"><i class="fa-solid fa-fire"></i> Burn</span>' : ''}
                    </div>

                    <div class="hm-capacity-block">
                        <div class="hm-cap-row">
                            <span class="text-muted">Beds: <strong style="color:var(--text-main);">${h.available_beds}</strong> / ${h.total_beds} <span style="opacity:0.75;">(${availPct}% free)</span></span>
                            <div class="hm-mini-controls">
                                <button type="button" class="hm-step-btn" data-action="bed-dec" data-id="${h.id}" title="Decrease available beds">-</button>
                                <button type="button" class="hm-step-btn" data-action="bed-inc" data-id="${h.id}" title="Increase available beds">+</button>
                            </div>
                        </div>
                        <div class="hm-progress-track">
                            <div class="hm-progress-fill" style="width:${availPct}%; background:${fillColor};"></div>
                        </div>
                        <div class="hm-cap-row" style="margin-top:0.15rem; min-height:24px;">
                            ${h.has_icu
                                ? `<span class="text-muted">ICU Beds: <strong style="color:var(--ambulance-cyan);">${h.icu_beds_available}</strong> available</span>
                                   <div class="hm-mini-controls">
                                       <button type="button" class="hm-step-btn" data-action="icu-dec" data-id="${h.id}" title="Decrease ICU beds">-</button>
                                       <button type="button" class="hm-step-btn" data-action="icu-inc" data-id="${h.id}" title="Increase ICU beds">+</button>
                                   </div>`
                                : `<span class="text-muted" style="opacity:0.65;">ICU Beds: Not equipped</span><span></span>`
                            }
                        </div>
                        <div class="hm-mini-stats">
                            <div class="hm-mini-stat-box"><span><i class="fa-solid fa-user-doctor"></i> ER Staff</span><strong>${h.emergency_staff_count}</strong></div>
                            <div class="hm-mini-stat-box"><span><i class="fa-solid fa-procedures"></i> Admitted</span><strong>${h.active_admissions_count}</strong></div>
                        </div>
                    </div>

                <div class="hm-card-actions">
                    <button type="button" class="hm-btn-sm admit" data-action="admit" data-id="${h.id}">
                        <i class="fa-solid fa-bed-pulse"></i> Admit
                    </button>
                    <button type="button" class="hm-btn-sm ${h.accepting_emergencies ? 'divert-on' : 'divert-off'}" data-action="toggle-diversion" data-id="${h.id}">
                        <i class="fa-solid ${h.accepting_emergencies ? 'fa-ban' : 'fa-circle-check'}"></i>
                        ${h.accepting_emergencies ? 'Divert' : 'Accept'}
                    </button>
                    <button type="button" class="hm-btn-sm" data-action="edit" data-id="${h.id}" title="Edit hospital">
                        <i class="fa-solid fa-pen"></i>
                    </button>
                    <button type="button" class="hm-btn-sm" data-action="focus" data-id="${h.id}" title="Focus on map">
                        <i class="fa-solid fa-crosshairs"></i>
                    </button>
                </div>
            </div>`;
        }).join('');
    }

    /* ══════ Capacity Chart (Chart.js) ══════ */
    function renderCapacityChart(list) {
        const canvas = document.getElementById('hm-capacity-chart');
        if (!canvas || typeof Chart === 'undefined') return;

        const labels = list.map(h => h.name.length > 18 ? h.name.slice(0, 16) + '…' : h.name);
        const availableData = list.map(h => h.available_beds);
        const occupiedData = list.map(h => h.occupied_beds);

        if (capacityChart) {
            capacityChart.destroy();
        }
        capacityChart = new Chart(canvas.getContext('2d'), {
            type: 'bar',
            data: {
                labels,
                datasets: [
                    {
                        label: 'Available Beds',
                        data: availableData,
                        backgroundColor: 'rgba(46, 213, 115, 0.75)',
                        borderRadius: 4,
                    },
                    {
                        label: 'Occupied Beds',
                        data: occupiedData,
                        backgroundColor: 'rgba(255, 71, 87, 0.55)',
                        borderRadius: 4,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        stacked: true,
                        ticks: { color: '#a4b0be', font: { size: 10 } },
                        grid: { display: false },
                    },
                    y: {
                        stacked: true,
                        ticks: { color: '#a4b0be', font: { size: 10 } },
                        grid: { color: 'rgba(255,255,255,0.06)' },
                    },
                },
                plugins: {
                    legend: {
                        labels: { color: '#f1f2f6', boxWidth: 12, font: { size: 11 } },
                    },
                },
            },
        });
    }

    /* ══════ Nearest Hospital Matcher ══════ */
    async function loadRecommendations() {
        const coords = document.getElementById('hm-match-area').value.split(',');
        const params = new URLSearchParams({ lat: coords[0], lng: coords[1] });
        if (document.getElementById('hm-match-icu').checked) params.set('icu', 'true');
        if (document.getElementById('hm-match-trauma').checked) params.set('trauma', 'true');
        if (document.getElementById('hm-match-burn').checked) params.set('burn', 'true');

        const data = await apiRequest(`${API_BASE}/recommend/?${params.toString()}`);
        const container = document.getElementById('hm-match-results');
        if (!data.hospitals.length) {
            container.innerHTML = `<div class="text-muted" style="font-size:0.8rem; text-align:center; padding:0.75rem;">No matching accepting hospitals found.</div>`;
            return;
        }
        container.innerHTML = data.hospitals.slice(0, 3).map((h, idx) => `
            <div class="hm-recommend-item">
                <div style="display:flex; align-items:center; gap:0.65rem;">
                    <span class="hm-rank-badge">#${idx + 1}</span>
                    <div>
                        <div style="font-size:0.84rem; font-weight:700;">${esc(h.name)}</div>
                        <div class="text-muted" style="font-size:0.72rem;">
                            ${h.distance_km} km • ~${h.eta_minutes} min • <strong style="color:var(--success);">${h.available_beds} beds</strong> (${h.icu_beds_available} ICU)
                        </div>
                    </div>
                </div>
                <button type="button" class="hm-btn-sm admit" data-action="admit" data-id="${h.id}">
                    Admit
                </button>
            </div>
        `).join('');
    }

    /* ══════ Admissions & Audit Log ══════ */
    async function loadAdmissions() {
        const statusVal = document.getElementById('hm-admission-status-filter').value;
        const url = statusVal ? `${API_BASE}/admissions/?status=${encodeURIComponent(statusVal)}` : `${API_BASE}/admissions/`;
        const rows = await apiRequest(url);
        const tbody = document.getElementById('hm-admissions-tbody');
        if (!rows.length) {
            tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:1.5rem; color:var(--text-muted);">No admissions matching filter.</td></tr>`;
            return;
        }
        tbody.innerHTML = rows.map(r => {
            const isAdmitted = r.status === 'admitted';
            const admittedTime = new Date(r.admitted_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
            return `
            <tr>
                <td>
                    <div style="font-weight:600;">${esc(r.patient_name)}</div>
                    <div class="text-muted" style="font-size:0.7rem;">${esc(r.case_code || 'No Code')} ${r.vehicle_id ? '• ' + esc(r.vehicle_id) : ''} • ${admittedTime}</div>
                </td>
                <td style="font-size:0.78rem;">${esc(r.hospital_name)}</td>
                <td><span class="hm-tag ${r.bed_type === 'icu' ? 'icu' : ''}">${esc(r.bed_type_display)}</span></td>
                <td><span class="alert-badge ${esc(r.severity)}">${esc(r.severity)}</span></td>
                <td><span class="hm-status-pill ${isAdmitted ? 'accepting' : 'inactive'}">${esc(r.status_display)}</span></td>
                <td>
                    ${isAdmitted
                        ? `<button type="button" class="hm-btn-sm" data-discharge-id="${r.id}"><i class="fa-solid fa-right-from-bracket"></i> Discharge</button>`
                        : `<span class="text-muted" style="font-size:0.72rem;">Completed</span>`
                    }
                </td>
            </tr>`;
        }).join('');
    }

    async function loadLogs() {
        const logs = await apiRequest(`${API_BASE}/logs/`);
        const container = document.getElementById('hm-logs-timeline');
        if (!logs.length) {
            container.innerHTML = `<div class="timeline-item"><div class="timeline-time">--:--</div><div class="timeline-text text-muted">No capacity events yet.</div></div>`;
            return;
        }
        container.innerHTML = logs.map(log => {
            const ts = new Date(log.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
            const cls = log.action === 'diversion_on' ? 'fire' : 'active';
            return `
            <div class="timeline-item ${cls}">
                <div class="timeline-time">${ts} • ${esc(log.hospital_name)}</div>
                <div class="timeline-text">${esc(log.action_display)} (${log.previous_available_beds} → ${log.new_available_beds} beds)</div>
                ${log.note ? `<div class="text-muted" style="font-size:0.72rem;">${esc(log.note)}</div>` : ''}
            </div>`;
        }).join('');
    }

    async function refreshAll() {
        try {
            await Promise.all([loadSummary(), loadHospitals(), loadAdmissions(), loadLogs(), loadRecommendations()]);
        } catch (err) {
            showToast(err.message, true);
        }
    }

    /* ══════ Hospital Add/Edit Modal ══════ */
    const hospitalModal = document.getElementById('hm-hospital-modal');
    const hospitalForm = document.getElementById('hm-hospital-form');
    const hospitalError = document.getElementById('hm-hospital-form-error');

    function openHospitalModal(hospital = null) {
        hospitalError.style.display = 'none';
        pickMode = true;
        document.getElementById('hm-map-hint').textContent = 'Tip: Click map to pick lat/lng';

        if (hospital) {
            document.getElementById('hm-hospital-modal-title').innerHTML = `<i class="fa-solid fa-pen text-cyan"></i> Edit ${esc(hospital.name)}`;
            document.getElementById('hm-field-id').value = hospital.id;
            document.getElementById('hm-field-name').value = hospital.name;
            document.getElementById('hm-field-address').value = hospital.address || '';
            document.getElementById('hm-field-lat').value = hospital.location_lat;
            document.getElementById('hm-field-lng').value = hospital.location_lng;
            document.getElementById('hm-field-total-beds').value = hospital.total_beds;
            document.getElementById('hm-field-available-beds').value = hospital.available_beds;
            document.getElementById('hm-field-icu-beds').value = hospital.icu_beds_available;
            document.getElementById('hm-field-staff').value = hospital.emergency_staff_count;
            document.getElementById('hm-field-has-icu').checked = hospital.has_icu;
            document.getElementById('hm-field-has-trauma').checked = hospital.has_trauma_center;
            document.getElementById('hm-field-has-burn').checked = hospital.has_burn_unit;
            document.getElementById('hm-field-is-active').checked = hospital.is_active;
            document.getElementById('hm-field-accepting').checked = hospital.accepting_emergencies;
            document.getElementById('hm-delete-hospital-btn').style.display = 'inline-flex';
        } else {
            document.getElementById('hm-hospital-modal-title').innerHTML = `<i class="fa-solid fa-hospital text-cyan"></i> Add Hospital`;
            hospitalForm.reset();
            document.getElementById('hm-field-id').value = '';
            document.getElementById('hm-field-lat').value = '12.9300';
            document.getElementById('hm-field-lng').value = '77.6250';
            document.getElementById('hm-field-total-beds').value = '150';
            document.getElementById('hm-field-available-beds').value = '40';
            document.getElementById('hm-field-icu-beds').value = '10';
            document.getElementById('hm-field-staff').value = '20';
            document.getElementById('hm-field-has-icu').checked = true;
            document.getElementById('hm-field-is-active').checked = true;
            document.getElementById('hm-field-accepting').checked = true;
            document.getElementById('hm-delete-hospital-btn').style.display = 'none';
        }
        hospitalModal.classList.add('open');
    }

    function closeHospitalModal() {
        pickMode = false;
        document.getElementById('hm-map-hint').textContent = 'Click marker for details';
        hospitalModal.classList.remove('open');
    }

    document.getElementById('hm-open-add-btn').addEventListener('click', () => openHospitalModal(null));
    document.getElementById('hm-close-hospital-modal').addEventListener('click', closeHospitalModal);
    document.getElementById('hm-cancel-hospital-modal').addEventListener('click', closeHospitalModal);
    document.getElementById('hm-field-zone-preset').addEventListener('change', (e) => {
        const zone = AREA_ZONES[e.target.value];
        if (!zone) return;
        document.getElementById('hm-field-lat').value = zone.center[0].toFixed(6);
        document.getElementById('hm-field-lng').value = zone.center[1].toFixed(6);
    });

    hospitalForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        hospitalError.style.display = 'none';
        const id = document.getElementById('hm-field-id').value;
        const payload = {
            name: document.getElementById('hm-field-name').value.trim(),
            address: document.getElementById('hm-field-address').value.trim(),
            location_lat: parseFloat(document.getElementById('hm-field-lat').value),
            location_lng: parseFloat(document.getElementById('hm-field-lng').value),
            total_beds: parseInt(document.getElementById('hm-field-total-beds').value, 10),
            available_beds: parseInt(document.getElementById('hm-field-available-beds').value, 10),
            icu_beds_available: parseInt(document.getElementById('hm-field-icu-beds').value || '0', 10),
            emergency_staff_count: parseInt(document.getElementById('hm-field-staff').value || '0', 10),
            has_icu: document.getElementById('hm-field-has-icu').checked,
            has_trauma_center: document.getElementById('hm-field-has-trauma').checked,
            has_burn_unit: document.getElementById('hm-field-has-burn').checked,
            is_active: document.getElementById('hm-field-is-active').checked,
            accepting_emergencies: document.getElementById('hm-field-accepting').checked,
        };
        try {
            if (id) {
                await apiRequest(`${API_BASE}/${id}/`, { method: 'PATCH', body: JSON.stringify(payload) });
                showToast(`Updated ${payload.name}`);
            } else {
                await apiRequest(`${API_BASE}/`, { method: 'POST', body: JSON.stringify(payload) });
                showToast(`Registered ${payload.name}`);
            }
            closeHospitalModal();
            notifyHospitalUpdate();
            await refreshAll();
        } catch (err) {
            hospitalError.textContent = err.message;
            hospitalError.style.display = 'block';
        }
    });

    document.getElementById('hm-delete-hospital-btn').addEventListener('click', async () => {
        const id = document.getElementById('hm-field-id').value;
        if (!id) return;
        const name = document.getElementById('hm-field-name').value;
        if (!window.confirm(`Delete hospital "${name}"?`)) return;
        try {
            await apiRequest(`${API_BASE}/${id}/`, { method: 'DELETE' });
            closeHospitalModal();
            showToast(`Deleted ${name}`);
            notifyHospitalUpdate();
            await refreshAll();
        } catch (err) {
            hospitalError.textContent = err.message;
            hospitalError.style.display = 'block';
        }
    });

    /* ══════ Admit Patient Modal ══════ */
    const admitModal = document.getElementById('hm-admit-modal');
    const admitForm = document.getElementById('hm-admit-form');
    const admitError = document.getElementById('hm-admit-form-error');

    function populateAdmissionHospitalSelect(selectedId = null) {
        const sel = document.getElementById('hm-admit-hospital');
        const currentVal = selectedId || sel.value;
        const accepting = hospitals.filter(h => h.is_active && h.accepting_emergencies && h.available_beds > 0);
        const list = accepting.length ? accepting : hospitals;
        sel.innerHTML = list.map(h =>
            `<option value="${h.id}">${esc(h.name)} (${h.available_beds} beds, ${h.icu_beds_available} ICU)</option>`
        ).join('');
        if (currentVal && Array.from(sel.options).some(o => o.value == currentVal)) {
            sel.value = currentVal;
        }
    }

    function openAdmitModal(hospitalId = null) {
        admitError.style.display = 'none';
        admitForm.reset();
        populateAdmissionHospitalSelect(hospitalId);
        admitModal.classList.add('open');
    }

    function closeAdmitModal() {
        admitModal.classList.remove('open');
    }

    document.getElementById('hm-open-admit-btn').addEventListener('click', () => openAdmitModal(null));
    document.getElementById('hm-close-admit-modal').addEventListener('click', closeAdmitModal);
    document.getElementById('hm-cancel-admit-modal').addEventListener('click', closeAdmitModal);

    admitForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        admitError.style.display = 'none';
        const payload = {
            hospital: parseInt(document.getElementById('hm-admit-hospital').value, 10),
            patient_name: document.getElementById('hm-admit-patient').value.trim(),
            case_code: document.getElementById('hm-admit-case').value.trim(),
            vehicle_id: document.getElementById('hm-admit-vehicle').value.trim(),
            bed_type: document.getElementById('hm-admit-bed-type').value,
            severity: document.getElementById('hm-admit-severity').value,
            notes: document.getElementById('hm-admit-notes').value.trim(),
        };
        try {
            await apiRequest(`${API_BASE}/admissions/`, { method: 'POST', body: JSON.stringify(payload) });
            closeAdmitModal();
            showToast(`Admitted ${payload.patient_name}`);
            notifyHospitalUpdate();
            await refreshAll();
        } catch (err) {
            admitError.textContent = err.message;
            admitError.style.display = 'block';
        }
    });

    /* ══════ Delegated Card & Table Actions ══════ */
    async function handleHospitalAction(action, id) {
        const hospital = hospitals.find(h => String(h.id) === String(id));
        try {
            if (action === 'bed-inc' || action === 'bed-dec') {
                const delta = action === 'bed-inc' ? 1 : -1;
                await apiRequest(`${API_BASE}/${id}/adjust-beds/`, {
                    method: 'POST',
                    body: JSON.stringify({ beds_delta: delta }),
                });
                showToast(`Adjusted beds (${delta > 0 ? '+1' : '-1'}) for ${hospital ? hospital.name : 'hospital'}`);
                notifyHospitalUpdate();
                await refreshAll();
            } else if (action === 'icu-inc' || action === 'icu-dec') {
                const delta = action === 'icu-inc' ? 1 : -1;
                await apiRequest(`${API_BASE}/${id}/adjust-beds/`, {
                    method: 'POST',
                    body: JSON.stringify({ icu_delta: delta }),
                });
                showToast(`Adjusted ICU beds (${delta > 0 ? '+1' : '-1'}) for ${hospital ? hospital.name : 'hospital'}`);
                notifyHospitalUpdate();
                await refreshAll();
            } else if (action === 'toggle-diversion') {
                const updated = await apiRequest(`${API_BASE}/${id}/toggle-diversion/`, {
                    method: 'POST',
                    body: JSON.stringify({}),
                });
                showToast(`${updated.name}: ${updated.accepting_emergencies ? 'Now Accepting Emergencies' : 'Placed on Diversion'}`);
                notifyHospitalUpdate();
                await refreshAll();
            } else if (action === 'edit' && hospital) {
                openHospitalModal(hospital);
            } else if (action === 'admit') {
                openAdmitModal(id);
            } else if (action === 'focus' && hospital) {
                map.flyTo([hospital.location_lat, hospital.location_lng], 15, { duration: 1 });
                if (markersById[hospital.id]) markersById[hospital.id].openPopup();
            }
        } catch (err) {
            showToast(err.message, true);
        }
    }

    document.getElementById('hm-cards-grid').addEventListener('click', (e) => {
        const btn = e.target.closest('[data-action]');
        if (!btn) return;
        handleHospitalAction(btn.dataset.action, btn.dataset.id);
    });

    document.getElementById('hm-match-results').addEventListener('click', (e) => {
        const btn = e.target.closest('[data-action]');
        if (!btn) return;
        handleHospitalAction(btn.dataset.action, btn.dataset.id);
    });

    document.getElementById('hm-admissions-tbody').addEventListener('click', async (e) => {
        const btn = e.target.closest('[data-discharge-id]');
        if (!btn) return;
        try {
            await apiRequest(`${API_BASE}/admissions/${btn.dataset.dischargeId}/discharge/`, {
                method: 'POST',
                body: JSON.stringify({}),
            });
            showToast('Patient discharged and bed released');
            notifyHospitalUpdate();
            await refreshAll();
        } catch (err) {
            showToast(err.message, true);
        }
    });

    /* ══════ Filter & Control Listeners ══════ */
    let searchTimer = null;
    document.getElementById('hm-search-input').addEventListener('input', () => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => loadHospitals().catch(err => showToast(err.message, true)), 250);
    });

    document.getElementById('hm-area-filter').addEventListener('change', (e) => {
        const areaId = e.target.value;
        const zone = AREA_ZONES[areaId];
        if (zone && zone.bounds) {
            map.flyToBounds(L.latLngBounds(zone.bounds).pad(0.15), { maxZoom: 14, duration: 0.9 });
        } else {
            map.flyToBounds(L.latLngBounds(
                [LIVE_MAP_BOUNDS.minLat, LIVE_MAP_BOUNDS.minLng],
                [LIVE_MAP_BOUNDS.maxLat, LIVE_MAP_BOUNDS.maxLng]
            ).pad(0.08), { maxZoom: 12, duration: 0.9 });
        }
        Promise.all([loadSummary(), loadHospitals()]).catch(err => showToast(err.message, true));
    });

    ['hm-status-filter', 'hm-filter-icu', 'hm-filter-trauma', 'hm-filter-burn'].forEach(elId => {
        document.getElementById(elId).addEventListener('change', () => {
            loadHospitals().catch(err => showToast(err.message, true));
        });
    });

    document.getElementById('hm-admission-status-filter').addEventListener('change', () => {
        loadAdmissions().catch(err => showToast(err.message, true));
    });

    document.getElementById('hm-match-btn').addEventListener('click', () => {
        loadRecommendations().catch(err => showToast(err.message, true));
    });

    ['hm-match-area', 'hm-match-icu', 'hm-match-trauma', 'hm-match-burn'].forEach(elId => {
        document.getElementById(elId).addEventListener('change', () => {
            loadRecommendations().catch(err => showToast(err.message, true));
        });
    });

    document.getElementById('hm-refresh-btn').addEventListener('click', refreshAll);

    /* ══════ Cross-Tab Live Updates (Ambulance Arrival / Bed Changes) ══════ */
    try {
        const hospBC = new BroadcastChannel('evrs-sim');
        hospBC.onmessage = (ev) => {
            if (!ev.data) return;
            if (ev.data.type === 'ev_arrived' || ev.data.type === 'hospital_updated' || ev.data.type === 'dispatch') {
                setTimeout(() => refreshAll().catch(() => {}), 350);
            }
        };
    } catch (e) {}

    /* ══════ Initial Load ══════ */
    refreshAll();
    setTimeout(() => map.invalidateSize(), 250);
});
