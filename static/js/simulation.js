/**
 * Dashboard integration for the EVRS Simulation Engine.
 * Wires the simulation engine to the dashboard UI panels.
 */
document.addEventListener('DOMContentLoaded', () => {
    'use strict';

    /* ══════ Initialize Leaflet Map ══════ */
    const map = L.map('map', { zoomControl: true }).setView([12.9300, 77.6250], 14);

    L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}', {
        attribution: 'Tiles &copy; Esri',
        maxNativeZoom: 17,
        maxZoom: 19,
    }).addTo(map);

    /* ══════ Event Log ══════ */
    function logEvent(type, text) {
        const now = new Date();
        const ts = now.toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' });
        console.log(`[${ts}] ${text}`);
    }

    /* ══════ GenAI Summary Renderer ══════ */
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text == null ? '' : String(text);
        return div.innerHTML;
    }

    function updateGenAIPanel(decision) {
        const summaryEl = document.getElementById('genai-summary');
        const badgeEl = document.getElementById('genai-provider-badge');
        if (!summaryEl || !decision || !decision.selected_hospital) return;

        const h = decision.selected_hospital;
        const layers = decision.pipeline_layers || {};
        const rlMode = (layers.decision && layers.decision.rl_mode) || decision.rl_mode || 'ppo';
        const rlScore = decision.rl_score != null ? decision.rl_score : '0.90';
        const sigId = (layers.decision_support && layers.decision_support.signal_priority) || 'Green Wave';

        if (badgeEl) {
            badgeEl.textContent = decision.ai_provider === 'gemini'
                ? 'Gemini + RL'
                : (decision.selection_mode === 'manual' ? 'Direct Override' : 'AI Pipeline Active');
        }
        const candidates = Array.isArray(decision.candidates_considered) ? decision.candidates_considered.slice(0, 3) : [];
        const candHtml = candidates.length
            ? `<div style="margin-top:0.25rem; border-top:1px solid rgba(255,255,255,0.06); padding-top:0.45rem;">
                <div style="font-size:0.68rem; text-transform:uppercase; letter-spacing:0.4px; color:var(--text-muted); margin-bottom:0.25rem;">Candidates Evaluated</div>
                ${candidates.map((c, idx) => `<div style="display:flex; justify-content:space-between; font-size:0.72rem; padding:0.15rem 0; color:${c.id === h.id ? 'var(--text-main)' : 'var(--text-muted)'};">
                    <span>${idx === 0 ? '★ ' : ''}${escapeHtml(c.name)}</span>
                    <span>${c.available_beds} beds • ${c.distance_km} km</span>
                </div>`).join('')}
               </div>`
            : '';

        summaryEl.innerHTML = `
            <div style="display:flex; flex-direction:column; gap:0.5rem;">
                <div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">
                    <strong style="color:var(--ambulance-cyan); font-size:0.86rem;">🏥 ${escapeHtml(h.name)}</strong>
                    <span class="hm-tag" style="color:var(--success); border-color:rgba(46,213,115,0.35); background:rgba(46,213,115,0.12);">${h.available_beds}/${h.total_beds} beds</span>
                </div>
                <div style="color:var(--text-main); font-size:0.79rem;">${escapeHtml(decision.analysis || decision.explanation)}</div>
                <div style="display:flex; flex-wrap:wrap; gap:0.35rem;">
                    <span class="hm-tag icu">${escapeHtml((decision.decision_mode || 'ai_balanced').replace('_', ' ').toUpperCase())}</span>
                    <span class="hm-tag zone">${escapeHtml(rlMode.toUpperCase())} (${rlScore})</span>
                    <span class="hm-tag" style="color:var(--corridor-green); border-color:rgba(118,255,3,0.3);">${escapeHtml(sigId)}</span>
                </div>
                <div style="font-size:0.71rem; color:var(--text-muted); display:flex; flex-wrap:wrap; gap:0.45rem;">
                    <span><i class="fa-solid fa-route"></i> ${decision.waypointCount} pts</span>
                    <span>• ${(decision.routeDistanceM / 1000).toFixed(2)} km</span>
                    <span>• ETA ${decision.routeEtaS}s</span>
                    <span>• ${escapeHtml(decision.route_source)}</span>
                </div>
                ${candHtml}
            </div>
        `;
    }

    /* ══════ Create Simulation Engine ══════ */
    const locSelect = document.getElementById('location-select');
    const hospSelect = document.getElementById('dispatch-hospital-select');
    const decisionModeSelect = document.getElementById('dispatch-decision-mode');
    const specialtySelect = document.getElementById('dispatch-specialty');
    const severitySelect = document.getElementById('dispatch-severity');

    function syncDecisionSelectState() {
        if (!decisionModeSelect || !hospSelect) return;
        const manualSelected = Boolean(hospSelect.value);
        decisionModeSelect.disabled = manualSelected;
        decisionModeSelect.style.opacity = manualSelected ? '0.55' : '1';
        decisionModeSelect.title = manualSelected
            ? 'Direct destination selected — AI decision criteria bypassed'
            : 'Criteria used when Destination Hospital is set to Auto';
        if (specialtySelect) {
            specialtySelect.disabled = manualSelected;
            specialtySelect.style.opacity = manualSelected ? '0.55' : '1';
        }
    }

    async function loadDispatchHospitals(activeAreaId) {
        if (!hospSelect) return;
        const prevVal = hospSelect.value;
        try {
            const resp = await fetch('/api/hospitals/');
            if (!resp.ok) return;
            const list = await resp.json();
            if (!Array.isArray(list)) return;
            const areaHospitals = list.filter(h => h.area_id === activeAreaId);
            const otherHospitals = list.filter(h => h.area_id !== activeAreaId);

            const makeOpt = (h, showArea) => {
                const statusTag = !h.accepting_emergencies
                    ? 'Diverting'
                    : (h.available_beds <= 0 ? 'Full' : `${h.available_beds}/${h.total_beds} beds`);
                const areaPrefix = showArea && h.area_name ? `[${h.area_name}] ` : '';
                return `<option value="${h.id}">${areaPrefix}${escapeHtml(h.name)} (${statusTag})</option>`;
            };

            let html = '<option value="">🤖 Auto — AI Decision</option>';
            if (areaHospitals.length) {
                html += `<optgroup label="Current Zone">${areaHospitals.map(h => makeOpt(h, false)).join('')}</optgroup>`;
            }
            if (otherHospitals.length) {
                html += `<optgroup label="Other Live Map Zones">${otherHospitals.map(h => makeOpt(h, true)).join('')}</optgroup>`;
            }
            hospSelect.innerHTML = html;
            if (prevVal && list.some(h => String(h.id) === String(prevVal))) {
                hospSelect.value = prevVal;
            }
            syncDecisionSelectState();
        } catch (err) {
            console.warn('Could not refresh Live Map hospital selector', err);
        }
    }

    if (hospSelect) {
        hospSelect.addEventListener('change', syncDecisionSelectState);
    }

    const sim = new EVRSimulation(map, {
        location: 'koramangala',
        speedMultiplier: 4,
        onStats: updateStats,
        onEmergencies: updateEmergencyPanels,
        onCorridors: updateCorridorPanel,
        onLog: logEvent,
        onGenAI: updateGenAIPanel,
        onLocationChange: (areaId) => {
            if (locSelect) locSelect.value = areaId;
            loadDispatchHospitals(areaId);
        },
    });
    loadDispatchHospitals(sim.locId);

    if (typeof BroadcastChannel !== 'undefined') {
        const simSyncCh = new BroadcastChannel('evrs-sim');
        simSyncCh.onmessage = (ev) => {
            if (!ev.data) return;
            if (ev.data.type === 'hospital_updated' || ev.data.type === 'ev_arrived') {
                setTimeout(() => {
                    loadDispatchHospitals(sim.locId);
                    refreshOutcomeKPIs();
                }, 250);
            } else if (ev.data.type === 'dispatch') {
                setTimeout(refreshOutcomeKPIs, 400);
            }
        };
    }

    async function refreshOutcomeKPIs() {
        try {
            const res = await fetch('/api/routing/outcomes/');
            if (!res.ok) return;
            const d = await res.json();
            const tt = d.travel_time || {};
            const en = d.energy_efficiency || {};
            const cg = d.congestion || {};
            const fl = d.flow || {};
            setText('kpi-out-tt', `-${tt.reduction_pct || 0}%`);
            setText('kpi-out-energy', `+${en.efficiency_gain_pct || 0}%`);
            setText('kpi-out-cong', `-${cg.reduction_pct || 0}%`);
            setText('kpi-out-flow', `${fl.optimized_speed_kmh || 0} km/h`);
        } catch (err) {}
    }
    refreshOutcomeKPIs();
    setInterval(refreshOutcomeKPIs, 8000);

    /* ══════ Stats Update ══════ */
    function updateStats(stats) {
        setText('sim-time', stats.simTime);
        setText('stat-active-evs', stats.activeEVs);
        setText('stat-signals-overridden', stats.signalsOverridden);
        setText('stat-corridors', stats.corridorsActive);
        setText('stat-total-signals', stats.totalSignals);
        setText('active-emergencies', stats.activeEVs);

        const avgEl = document.getElementById('avg-speed');
        if (avgEl) avgEl.innerHTML = `${stats.avgSpeed} <span style="font-size:1rem;color:var(--text-muted)">km/h</span>`;

        // Nav badge
        const badge = document.getElementById('nav-emergency-badge');
        if (badge) {
            badge.textContent = stats.activeEVs;
            badge.style.display = stats.activeEVs > 0 ? 'flex' : 'none';
        }
    }

    /* ══════ Emergency Alerts Panel ══════ */
    function updateEmergencyPanels(emergencies) {
        const alertsEl = document.getElementById('emergency-alerts');
        if (alertsEl) {
            let newAlertsHtml = '';
            if (emergencies.length === 0) {
                newAlertsHtml = `<div style="text-align:center;padding:0.75rem;color:var(--text-muted);font-size:0.85rem;">
                    <i class="fa-solid fa-check-circle" style="color:var(--success);margin-right:4px;"></i> All clear — no active emergencies
                </div>`;
            } else {
                newAlertsHtml = emergencies.map(em => {
                    const isFire = em.type === 'fire_engine';
                    const isPolice = em.type === 'police_car';
                    const severity = isFire ? 'critical' : isPolice ? 'high' : 'high';
                    const icon = isFire ? 'fa-fire-flame-curved' : isPolice ? 'fa-shield-halved' : 'fa-truck-medical';
                    const typeIcon = isFire ? 'fire' : isPolice ? 'police' : 'ambulance';
                    const title = isFire ? 'Fire Engine Dispatched' : isPolice ? 'Police Car Dispatched' : 'Ambulance En Route';
                    return `<div class="emergency-alert ${severity}">
                        <div class="alert-icon ${typeIcon}"><i class="fa-solid ${icon}"></i></div>
                        <div class="alert-content">
                            <div class="alert-title">${title}</div>
                            <div class="alert-detail">${em.id} • ${em.speed} km/h • ETA ${em.eta}s • → ${em.destination}</div>
                        </div>
                        <span class="alert-badge ${severity}">${severity}</span>
                    </div>`;
                }).join('');
            }
            if (alertsEl._lastHtml !== newAlertsHtml) {
                alertsEl.innerHTML = newAlertsHtml;
                alertsEl._lastHtml = newAlertsHtml;
            }
        }

        // Traffic Control routes panel
        const tcEl = document.getElementById('traffic-control-routes');
        if (tcEl) {
            let newTcHtml = '';
            if (emergencies.length === 0) {
                newTcHtml = `<div style="text-align:center; padding:1rem; color:var(--text-muted);">
                    <i class="fa-solid fa-shield-halved" style="font-size:1.5rem; opacity:0.3; display:block; margin-bottom:0.5rem;"></i>
                    No active emergencies. Traffic is flowing normally.
                </div>`;
            } else {
                newTcHtml = emergencies.map(em => {
                    const isFire = em.type === 'fire_engine';
                    const isPolice = em.type === 'police_car';
                    const cls = isFire ? 'fire' : isPolice ? 'police' : 'ambulance';
                    const name = isFire ? '🔥 Fire Engine' : isPolice ? '🚔 Police Car' : '🚑 Ambulance';
                    return `<div class="corridor-item">
                        <div class="corridor-indicator ${cls}"></div>
                        <div class="corridor-info">
                            <div class="corridor-vehicle">${name}</div>
                            <div class="corridor-detail">${em.id} • ${(em.distance / 1000).toFixed(1)} km • ${em.progress}% complete • Clearing traffic</div>
                        </div>
                        <div class="corridor-eta" style="color:${isFire ? 'var(--fire-orange)' : isPolice ? '#448aff' : 'var(--ambulance-cyan)'};">
                            ETA ${em.eta}s
                        </div>
                    </div>`;
                }).join('');
            }
            if (tcEl._lastHtml !== newTcHtml) {
                tcEl.innerHTML = newTcHtml;
                tcEl._lastHtml = newTcHtml;
            }
        }

        // Live Active Mission HUD overlay
        const hudEl = document.getElementById('live-mission-hud');
        if (hudEl) {
            if (!emergencies.length) {
                hudEl.style.display = 'none';
            } else {
                const tracked = emergencies.find(e => e.type === 'ambulance') || emergencies[0];
                const remainingKm = (((100 - tracked.progress) / 100) * (tracked.distance / 1000)).toFixed(2);
                const icon = tracked.type === 'fire_engine' ? '🔥' : (tracked.type === 'police_car' ? '🚔' : '🚑');
                hudEl.style.display = 'block';
                hudEl.innerHTML = `
                    <div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">
                        <strong style="color:var(--ambulance-cyan);">${icon} ${escapeHtml(tracked.id)} Live Tracking</strong>
                        <span class="hm-tag" style="color:var(--corridor-green); border-color:rgba(118,255,3,0.35); padding:1px 6px;">${tracked.progress}%</span>
                    </div>
                    <div style="color:var(--text-muted); margin-top:0.2rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">→ ${escapeHtml(tracked.destination)}</div>
                    <div class="live-hud-bar"><div class="live-hud-bar-fill" style="width:${tracked.progress}%;"></div></div>
                    <div style="display:flex; justify-content:space-between; color:var(--text-muted); font-size:0.71rem;">
                        <span><strong style="color:var(--text-main);">${remainingKm} km</strong> left</span>
                        <span><strong style="color:var(--text-main);">${tracked.speed} km/h</strong></span>
                        <span>ETA <strong style="color:var(--corridor-green);">${tracked.eta}s</strong></span>
                    </div>
                `;
            }
        }
    }

    /* ══════ Corridor Panel ══════ */
    function updateCorridorPanel(corridors) {
        // Already handled in emergency panels
    }

    /* ══════ Location Selector ══════ */
    if (locSelect) {
        locSelect.addEventListener('change', (e) => {
            sim.setLocation(e.target.value);
            loadDispatchHospitals(e.target.value);
        });
    }

    /* ══════ Controls ══════ */
    const btnStart = document.getElementById('btn-start');
    const btnStop = document.getElementById('btn-stop');

    if (btnStart) {
        btnStart.addEventListener('click', () => {
            sim.start();
            btnStart.innerHTML = '<i class="fa-solid fa-play"></i> Running';
            btnStart.disabled = true;
            setTimeout(() => {
                btnStart.innerHTML = '<i class="fa-solid fa-play"></i> Start';
                btnStart.disabled = false;
            }, 2000);
        });
    }

    if (btnStop) {
        btnStop.addEventListener('click', () => sim.stop());
    }

    /* ══════ Quick Dispatch from Dashboard ══════ */
    const dispatchBtns = document.querySelectorAll('[data-dispatch]');
    dispatchBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const evType = btn.dataset.type || 'ambulance';
            const area = btn.dataset.area || sim.locId;
            const severity = (severitySelect && severitySelect.value) || btn.dataset.severity || 'high';
            const preferredHospitalId = hospSelect && hospSelect.value ? parseInt(hospSelect.value, 10) : null;
            const decisionMode = (decisionModeSelect && decisionModeSelect.value) || 'ai_balanced';
            const specVal = specialtySelect ? specialtySelect.value : '';
            const requiredResources = specVal ? [specVal] : null;
            sim.dispatch(evType, area, {
                severity,
                preferredHospitalId,
                decisionMode,
                requiredResources,
            });
        });
    });

    /* ══════ Scenario & Stress Test Controls ══════ */
    const btnHazard = document.getElementById('btn-inject-hazard');
    const btnWave = document.getElementById('btn-mass-wave');
    const btnClear = document.getElementById('btn-clear-sim');

    if (btnHazard) {
        btnHazard.addEventListener('click', async () => {
            btnHazard.disabled = true;
            btnHazard.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Rerouting...';
            try {
                await sim.injectHazardAndReroute();
                refreshOutcomeKPIs();
            } finally {
                btnHazard.disabled = false;
                btnHazard.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i> Hazard Reroute';
            }
        });
    }

    if (btnWave) {
        btnWave.addEventListener('click', async () => {
            btnWave.disabled = true;
            btnWave.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Launching...';
            try {
                await sim.dispatchMultiUnitWave(sim.locId);
                refreshOutcomeKPIs();
            } finally {
                btnWave.disabled = false;
                btnWave.innerHTML = '<i class="fa-solid fa-layer-group"></i> 4-Unit Wave';
            }
        });
    }

    if (btnClear) {
        btnClear.addEventListener('click', () => sim._clearAllEVs());
    }

    /* ══════ Auto-start simulation ══════ */
    sim.start();

    // Check for pending dispatches from the Dispatch page
    const pendingStr = sessionStorage.getItem('evrs_pending_dispatches');
    if (pendingStr) {
        try {
            const pending = JSON.parse(pendingStr);
            const now = Date.now();
            pending.forEach(p => {
                // Only process dispatches from the last 5 minutes (300,000 ms)
                if (now - p.timestamp < 300000) {
                    sim.dispatch(p.type, p.area, {
                        severity: p.severity || 'high',
                        preferredHospitalId: p.preferredHospitalId || null,
                        decisionMode: p.decisionMode || 'ai_balanced',
                        requiredResources: p.requiredResources || null,
                        originPos: p.originPos || null,
                        precomputedDecision: p.precomputed || null,
                    });
                }
            });
        } catch (e) {
            console.error('Failed to parse pending dispatches', e);
        }
        sessionStorage.removeItem('evrs_pending_dispatches');
    }

    /* ══════ 6-Layer Architecture Telemetry Modal ══════ */
    const pipelineBtn = document.getElementById('btn-inspect-pipeline');
    const pipelineModal = document.getElementById('pipeline-modal');
    const pipelineBody = document.getElementById('pipeline-modal-body');
    const closePipelineBtn = document.getElementById('close-pipeline-modal');

    async function openPipelineModal() {
        if (!pipelineModal || !pipelineBody) return;
        pipelineModal.classList.add('open');
        pipelineBody.innerHTML = '<div class="text-muted" style="text-align:center; padding:1.5rem;">Fetching live telemetry across all 6 workflow layers...</div>';
        try {
            const res = await fetch('/api/intelligence/pipeline/telemetry/');
            if (!res.ok) throw new Error('Unable to load pipeline telemetry');
            const t = await res.json();
            const perc = t.perception || {};
            const ma = t.multi_agent || {};
            const intel = t.intelligence || {};
            const ds = t.decision_support || {};
            const simMeta = t.simulation || {};
            const fb = t.feedback || {};
            const out = t.outcomes || {};
            const oTT = out.travel_time || {};
            const oEN = out.energy_efficiency || {};
            const oCG = out.congestion || {};
            const oFL = out.flow || {};

            pipelineBody.innerHTML = `
                <div style="display:grid; grid-template-columns:1fr 1fr; gap:0.75rem;">
                    <div class="hm-capacity-block">
                        <div class="hm-tag zone" style="align-self:flex-start;">1. Perception Layer</div>
                        <div>World Snapshots: <strong>${perc.snapshots_count || 0}</strong></div>
                        <div class="text-muted">Latest Hazards: ${perc.latest_hazards || 0}</div>
                    </div>
                    <div class="hm-capacity-block">
                        <div class="hm-tag icu" style="align-self:flex-start;">2. Multi-Agent &amp; BDI Layer</div>
                        <div>Agent Decisions Logged: <strong>${ma.agent_logs_count || 0}</strong></div>
                        <div class="text-muted">Inter-Agent Messages: ${ma.agent_messages_count || 0}</div>
                    </div>
                    <div class="hm-capacity-block">
                        <div class="hm-tag trauma" style="align-self:flex-start;">3. Intelligent Decision (RL + GenAI)</div>
                        <div>RL Engine: <strong>${escapeHtml(intel.active_model || 'PPO')}</strong></div>
                        <div class="text-muted">GenAI: ${escapeHtml(intel.genai_mode || 'Clinical Advisor')}</div>
                    </div>
                    <div class="hm-capacity-block">
                        <div class="hm-tag" style="align-self:flex-start; color:var(--corridor-green); border-color:rgba(118,255,3,0.3);">4. Decision Support &amp; Hospitals</div>
                        <div>Routes Computed: <strong>${ds.total_routes || 0}</strong> (${ds.active_green_corridors || 0} active corridors)</div>
                        <div class="text-muted">Accepting Hospitals: ${ds.accepting_hospitals || 0} (${ds.available_beds || 0} beds • ${ds.active_admissions || 0} admitted)</div>
                    </div>
                    <div class="hm-capacity-block">
                        <div class="hm-tag burn" style="align-self:flex-start;">5. Simulation Environment</div>
                        <div>Mode: <strong>${escapeHtml(simMeta.mode || 'Interactive')}</strong></div>
                        <div class="text-muted">SUMO Config: ${simMeta.sumo_config_present ? 'Present (city.sumocfg)' : 'Web Mode'}</div>
                    </div>
                    <div class="hm-capacity-block">
                        <div class="hm-tag" style="align-self:flex-start; color:var(--success); border-color:rgba(46,213,115,0.3);">6. Continuous Feedback</div>
                        <div>Telemetry Points: <strong>${fb.metrics_count || 0}</strong></div>
                        <div class="text-muted">Avg Speed: ${fb.avg_speed_ms || 0} m/s • Avg RL Reward: ${fb.avg_rl_reward || 0}</div>
                    </div>
                </div>
                <div class="hm-capacity-block">
                    <div class="hm-tag icu" style="align-self:flex-start;">System Output Parameters (Travel Time • Energy Efficiency • Congestion • Flow)</div>
                    <div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:0.5rem;">
                        <div><span class="text-muted" style="font-size:0.7rem;">Travel Time</span><br><strong class="text-cyan">-${oTT.reduction_pct || 0}%</strong> (${oTT.optimized_avg_s || 0}s)</div>
                        <div><span class="text-muted" style="font-size:0.7rem;">Energy Eff.</span><br><strong class="text-corridor">+${oEN.efficiency_gain_pct || 0}%</strong> (${(oEN.total_energy_saved_kwh || 0).toFixed(2)} kWh)</div>
                        <div><span class="text-muted" style="font-size:0.7rem;">Congestion</span><br><strong class="text-warning">-${oCG.reduction_pct || 0}%</strong> (${oCG.mitigated_avg_pct || 0}%)</div>
                        <div><span class="text-muted" style="font-size:0.7rem;">Traffic Flow</span><br><strong style="color:var(--success);">${oFL.optimized_speed_kmh || 0} km/h</strong> (${oFL.optimized_throughput_veh_hr || 0}/h)</div>
                    </div>
                </div>
                <div class="hm-capacity-block">
                    <div class="hm-tag icu" style="align-self:flex-start;">Recent Multi-Agent Decisions</div>
                    ${(ma.recent_logs || []).slice(0, 5).map(l => `<div>• <strong>[${escapeHtml(l.agent_type.toUpperCase())}]</strong> ${escapeHtml(l.action)} — <span class="text-muted">${escapeHtml(l.reasoning)}</span></div>`).join('') || '<div class="text-muted">Dispatch an emergency to populate BDI agent reasoning logs.</div>'}
                </div>
            `;
        } catch (err) {
            pipelineBody.innerHTML = `<div style="color:var(--severity-critical); padding:1rem;">${escapeHtml(err.message)}</div>`;
        }
    }

    if (pipelineBtn) pipelineBtn.addEventListener('click', openPipelineModal);
    if (closePipelineBtn) closePipelineBtn.addEventListener('click', () => pipelineModal.classList.remove('open'));
    if (pipelineModal) {
        pipelineModal.addEventListener('click', (e) => {
            if (e.target === pipelineModal) pipelineModal.classList.remove('open');
        });
    }

    /* ══════ Helper ══════ */
    function setText(id, value) {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    }
});
