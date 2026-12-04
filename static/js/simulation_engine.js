/**
 * EVRS Client-Side Simulation Engine
 * ───────────────────────────────────
 * Generates realistic traffic, dispatches emergency vehicles via OSRM routing,
 * animates movement along real roads, manages green corridors, and updates all
 * dashboard panels in real-time — all without SUMO.
 */

(function (window) {
    'use strict';

    /* ═══════════════════ LOCATION PROFILES ═══════════════════ */
    const LOCATIONS = {
        koramangala: {
            id: 'koramangala', name: 'Koramangala',
            center: [12.9300, 77.6250], zoom: 14,
            bounds: [[12.918, 77.608], [12.942, 77.642]],
            hospitals: [
                { name: 'Fortis Hospital', lat: 12.9264, lng: 77.6100 },
                { name: 'Sakra World Hospital', lat: 12.9249, lng: 77.6480 },
                { name: "St. John's Hospital", lat: 12.9290, lng: 77.6170 },
            ],
            fireStations: [
                { name: 'Koramangala Fire Station', lat: 12.9350, lng: 77.6190 },
                { name: 'Madiwala Fire Station', lat: 12.9210, lng: 77.6280 },
            ],
            policeStations: [
                { name: 'Koramangala Police Station', lat: 12.9320, lng: 77.6260 },
                { name: 'Madiwala Police Station', lat: 12.9230, lng: 77.6350 },
            ],
            hotspots: [
                { lat: 12.9340, lng: 77.6210 }, { lat: 12.9280, lng: 77.6150 },
                { lat: 12.9310, lng: 77.6300 }, { lat: 12.9260, lng: 77.6220 },
            ],
        },
        indiranagar: {
            id: 'indiranagar', name: 'Indiranagar',
            center: [12.9784, 77.6408], zoom: 14,
            bounds: [[12.968, 77.628], [12.990, 77.655]],
            hospitals: [
                { name: 'Manipal Hospital', lat: 12.9594, lng: 77.6446 },
                { name: 'Vikram Hospital', lat: 12.9810, lng: 77.6320 },
            ],
            fireStations: [
                { name: 'Indiranagar Fire Station', lat: 12.9780, lng: 77.6450 },
            ],
            policeStations: [
                { name: 'Indiranagar Police Station', lat: 12.9760, lng: 77.6380 },
            ],
            hotspots: [
                { lat: 12.9816, lng: 77.6376 }, { lat: 12.9618, lng: 77.6376 },
                { lat: 12.9780, lng: 77.6390 }, { lat: 12.9750, lng: 77.6440 },
            ],
        },
        mg_road: {
            id: 'mg_road', name: 'MG Road / Brigade Road',
            center: [12.9716, 77.6070], zoom: 15,
            bounds: [[12.964, 77.594], [12.980, 77.618]],
            hospitals: [
                { name: 'Mallya Hospital', lat: 12.9730, lng: 77.5968 },
                { name: 'Hosmat Hospital', lat: 12.9680, lng: 77.6095 },
            ],
            fireStations: [
                { name: 'MG Road Fire Station', lat: 12.9740, lng: 77.6040 },
            ],
            policeStations: [
                { name: 'Cubbon Park Police Station', lat: 12.9755, lng: 77.5995 },
                { name: 'MG Road Police Station', lat: 12.9700, lng: 77.6100 },
            ],
            hotspots: [
                { lat: 12.9706, lng: 77.6060 }, { lat: 12.9793, lng: 77.6006 },
                { lat: 12.9720, lng: 77.6068 }, { lat: 12.9700, lng: 77.6010 },
            ],
        },
        whitefield: {
            id: 'whitefield', name: 'Whitefield',
            center: [12.9698, 77.7500], zoom: 14,
            bounds: [[12.955, 77.730], [12.990, 77.770]],
            hospitals: [
                { name: 'Columbia Asia Hospital', lat: 12.9606, lng: 77.7428 },
                { name: 'Narayana Health', lat: 12.9750, lng: 77.7550 },
            ],
            fireStations: [
                { name: 'Whitefield Fire Station', lat: 12.9680, lng: 77.7460 },
            ],
            policeStations: [
                { name: 'Whitefield Police Station', lat: 12.9710, lng: 77.7520 },
            ],
            hotspots: [
                { lat: 12.9700, lng: 77.7490 }, { lat: 12.9564, lng: 77.7400 },
                { lat: 12.9800, lng: 77.7350 }, { lat: 12.9650, lng: 77.7520 },
            ],
        },
        jayanagar: {
            id: 'jayanagar', name: 'Jayanagar',
            center: [12.9250, 77.5938], zoom: 14,
            bounds: [[12.912, 77.575], [12.940, 77.610]],
            hospitals: [
                { name: 'Jayadeva Hospital', lat: 12.9168, lng: 77.5994 },
                { name: 'Sagar Hospital', lat: 12.9119, lng: 77.5781 },
            ],
            fireStations: [
                { name: 'Jayanagar Fire Station', lat: 12.9280, lng: 77.5850 },
            ],
            policeStations: [
                { name: 'Jayanagar Police Station', lat: 12.9300, lng: 77.5920 },
            ],
            hotspots: [
                { lat: 12.9365, lng: 77.5825 }, { lat: 12.9186, lng: 77.5826 },
                { lat: 12.9254, lng: 77.5830 }, { lat: 12.9300, lng: 77.5900 },
            ],
        },
        electronic_city: {
            id: 'electronic_city', name: 'Electronic City',
            center: [12.8450, 77.6630], zoom: 14,
            bounds: [[12.830, 77.648], [12.860, 77.680]],
            hospitals: [
                { name: 'Narayana Multispeciality', lat: 12.8600, lng: 77.6500 },
                { name: 'Sparsh Hospital', lat: 12.8500, lng: 77.6700 },
            ],
            fireStations: [
                { name: 'Electronic City Fire Station', lat: 12.8460, lng: 77.6580 },
            ],
            policeStations: [
                { name: 'Electronic City Police Station', lat: 12.8420, lng: 77.6650 },
            ],
            hotspots: [
                { lat: 12.8496, lng: 77.6604 }, { lat: 12.8428, lng: 77.6600 },
                { lat: 12.8344, lng: 77.6631 }, { lat: 12.8550, lng: 77.6650 },
            ],
        },
    };

    /* ═══════════════════ UTILITY FUNCTIONS ═══════════════════ */

    function haversine(lat1, lng1, lat2, lng2) {
        const R = 6371000;
        const dLat = (lat2 - lat1) * Math.PI / 180;
        const dLng = (lng2 - lng1) * Math.PI / 180;
        const a = Math.sin(dLat / 2) ** 2 +
            Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
            Math.sin(dLng / 2) ** 2;
        return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }

    function pathLength(route) {
        let len = 0;
        for (let i = 1; i < route.length; i++)
            len += haversine(route[i - 1][0], route[i - 1][1], route[i][0], route[i][1]);
        return len;
    }

    function interpolatePath(route, progress) {
        if (!route || route.length < 2) return route ? route[0] : [0, 0];
        const total = pathLength(route);
        let target = Math.max(0, Math.min(1, progress)) * total;
        let acc = 0;
        for (let i = 1; i < route.length; i++) {
            const seg = haversine(route[i - 1][0], route[i - 1][1], route[i][0], route[i][1]);
            if (acc + seg >= target || i === route.length - 1) {
                const t = seg > 0 ? (target - acc) / seg : 0;
                return [
                    route[i - 1][0] + t * (route[i][0] - route[i - 1][0]),
                    route[i - 1][1] + t * (route[i][1] - route[i - 1][1]),
                ];
            }
            acc += seg;
        }
        return route[route.length - 1];
    }

    function randomInBounds(bounds) {
        return [
            bounds[0][0] + Math.random() * (bounds[1][0] - bounds[0][0]),
            bounds[0][1] + Math.random() * (bounds[1][1] - bounds[0][1]),
        ];
    }

    function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

    /** Find the nearest item from a list based on lat/lng. */
    function findNearest(lat, lng, items) {
        let best = items[0], bestD = Infinity;
        for (const item of items) {
            const d = haversine(lat, lng, item.lat, item.lng);
            if (d < bestD) { bestD = d; best = item; }
        }
        return best;
    }

    /* ═══════════════════ FETCH OSRM ROUTE ═══════════════════ */

    async function fetchOSRMRoute(lat1, lng1, lat2, lng2) {
        const url = `https://router.project-osrm.org/route/v1/driving/${lng1},${lat1};${lng2},${lat2}?overview=full&geometries=geojson&steps=false`;
        const res = await fetch(url);
        if (!res.ok) throw new Error('OSRM fetch failed');
        const data = await res.json();
        if (data.routes && data.routes.length > 0) {
            return data.routes[0].geometry.coordinates.map(c => [c[1], c[0]]);
        }
        throw new Error('No OSRM route returned');
    }

    function fallbackRoute(lat1, lng1, lat2, lng2) {
        // Create a curved route through random intermediate points
        const pts = [[lat1, lng1]];
        const steps = 6 + Math.floor(Math.random() * 4);
        for (let i = 1; i < steps; i++) {
            const t = i / steps;
            pts.push([
                lat1 + t * (lat2 - lat1) + (Math.random() - 0.5) * 0.004,
                lng1 + t * (lng2 - lng1) + (Math.random() - 0.5) * 0.004,
            ]);
        }
        pts.push([lat2, lng2]);
        return pts;
    }

    /* ═══════════════════ ICONS ═══════════════════ */

    /** EV color scheme lookup */
    const EV_COLORS = {
        ambulance:   { color: '#00e5ff', glow: 'rgba(0,229,255,0.8)',   anim: 'emergency-pulse-cyan',   label: '+',  labelStyle: 'font-size:11px;color:#0f111a;font-weight:900;' },
        fire_engine: { color: '#ff6d00', glow: 'rgba(255,109,0,0.8)',   anim: 'emergency-pulse-orange', label: '🔥', labelStyle: 'font-size:10px;' },
        police_car:  { color: '#448aff', glow: 'rgba(68,138,255,0.8)',  anim: 'emergency-pulse-blue',   label: '🚔', labelStyle: 'font-size:10px;' },
    };

    function evIcon(type) {
        const c = EV_COLORS[type] || EV_COLORS.ambulance;
        return L.divIcon({
            className: 'ev-marker',
            html: `<div style="width:20px;height:20px;border-radius:50%;background:radial-gradient(circle,${c.color} 30%,${c.glow.replace('0.8', '0.3')} 70%);box-shadow:0 0 18px ${c.glow},0 0 36px ${c.glow.replace('0.8', '0.35')};animation:${c.anim} 1.2s infinite;display:flex;align-items:center;justify-content:center;border:2px solid rgba(255,255,255,0.9);"><span style="${c.labelStyle}">${c.label}</span></div>`,
            iconSize: [20, 20], iconAnchor: [10, 10],
        });
    }

    function hospitalIcon() {
        return L.divIcon({
            className: 'hospital-marker',
            html: '<div style="width:18px;height:18px;border-radius:3px;background:#ff1744;display:flex;align-items:center;justify-content:center;box-shadow:0 0 10px rgba(255,23,68,0.6);border:1.5px solid rgba(255,255,255,0.8);"><span style="font-size:10px;font-weight:900;color:white;">H</span></div>',
            iconSize: [18, 18], iconAnchor: [9, 9],
        });
    }

    function fireStationIcon() {
        return L.divIcon({
            className: 'fire-station-marker',
            html: '<div style="width:18px;height:18px;border-radius:3px;background:#ff6d00;display:flex;align-items:center;justify-content:center;box-shadow:0 0 10px rgba(255,109,0,0.6);border:1.5px solid rgba(255,255,255,0.8);"><span style="font-size:10px;font-weight:900;color:white;">F</span></div>',
            iconSize: [18, 18], iconAnchor: [9, 9],
        });
    }

    function policeStationIcon() {
        return L.divIcon({
            className: 'police-station-marker',
            html: '<div style="width:18px;height:18px;border-radius:3px;background:#448aff;display:flex;align-items:center;justify-content:center;box-shadow:0 0 10px rgba(68,138,255,0.6);border:1.5px solid rgba(255,255,255,0.8);"><span style="font-size:10px;font-weight:900;color:white;">P</span></div>',
            iconSize: [18, 18], iconAnchor: [9, 9],
        });
    }

    function trafficIcon() {
        return L.divIcon({
            className: 'traffic-marker',
            html: '<div style="width:6px;height:6px;border-radius:50%;background:#78909c;box-shadow:0 0 3px rgba(120,144,156,0.5);"></div>',
            iconSize: [6, 6], iconAnchor: [3, 3],
        });
    }

    function routeTrafficIcon(clearing) {
        const bg = clearing ? '#ffa502' : '#b0bec5';
        const glow = clearing ? '0 0 8px rgba(255,165,2,0.6)' : '0 0 3px rgba(176,190,197,0.5)';
        const size = clearing ? 8 : 7;
        return L.divIcon({
            className: 'route-traffic-marker',
            html: `<div style="width:${size}px;height:${size}px;border-radius:50%;background:${bg};box-shadow:${glow};transition:all 0.3s;"></div>`,
            iconSize: [size, size], iconAnchor: [size / 2, size / 2],
        });
    }

    function corridorSignalIcon(active) {
        if (active) {
            return L.divIcon({
                className: 'signal-corridor',
                html: '<div style="width:12px;height:12px;border-radius:50%;background:#76ff03;box-shadow:0 0 12px rgba(118,255,3,0.8),0 0 24px rgba(118,255,3,0.4);animation:emergency-pulse-green 1.5s infinite;border:1.5px solid rgba(255,255,255,0.7);"></div>',
                iconSize: [12, 12], iconAnchor: [6, 6],
            });
        }
        return L.divIcon({
            className: 'signal-normal',
            html: '<div style="width:8px;height:8px;border-radius:50%;background:#455a64;box-shadow:0 0 4px rgba(69,90,100,0.5);border:1px solid rgba(255,255,255,0.15);"></div>',
            iconSize: [8, 8], iconAnchor: [4, 4],
        });
    }

    /* ═══════════════════ EV DISPLAY NAMES ═══════════════════ */

    const EV_DISPLAY = {
        ambulance:   { emoji: '🚑', name: 'Ambulance',   prefix: 'amb_' },
        fire_engine: { emoji: '🔥', name: 'Fire Engine', prefix: 'fire_' },
        police_car:  { emoji: '🚔', name: 'Police Car',  prefix: 'pol_' },
    };

    /* ═══════════════════ SIMULATION ENGINE ═══════════════════ */

    class EVRSimulation {
        constructor(map, opts = {}) {
            this.map = map;
            this.opts = opts;
            this.running = false;
            this.simTime = 0;
            this.lastTS = 0;
            this._uiAccum = 0;       // accumulator for throttled UI updates
            this._uiInterval = 1.0;  // update UI at 1 Hz (every 1000ms) to stop layout shift flickering
            this.speedMul = opts.speedMultiplier || 4;
            this.locId = opts.location || 'koramangala';

            // Layers & Data
            this.traffic = {};          // { id: { lat, lng, dir, speed, marker } }
            this.evs = {};              // { id: { type, route, len, speed, progress, marker, ... } }
            this.routeLines = {};       // { evId: L.polyline }
            this.routeGlows = {};       // { evId: L.polyline }
            this.routeTraffic = {};     // { evId: [{ marker, routePos, cleared }] }
            this.signals = {};          // { evId: [{ lat, lng, marker, active }] }
            this.hospitalMarkers = [];
            this.fireStationMarkers = [];
            this.policeStationMarkers = [];
            this.hazardMarkers = [];
            this.liveHospitals = [];

            this.trafficCount = 0;
            this.evCount = 0;
            this.lastGenAI = null;

            // Callbacks
            this.onStats = opts.onStats || (() => { });
            this.onEmergencies = opts.onEmergencies || (() => { });
            this.onCorridors = opts.onCorridors || (() => { });
            this.onLog = opts.onLog || (() => { });
            this.onGenAI = opts.onGenAI || (() => { });
            this.onLocationChange = opts.onLocationChange || (() => { });

            // Persist simulation state before leaving the page
            this._onPageHide = () => this._saveState();
            window.addEventListener('pagehide', this._onPageHide);
            window.addEventListener('beforeunload', this._onPageHide);

            // BroadcastChannel for cross-tab
            try {
                this.bc = new BroadcastChannel('evrs-sim');
                this.bc.onmessage = (e) => this._onBC(e.data);
            } catch (e) { this.bc = null; }

            // Dash-offset animation for route lines
            this.dashOff = 0;
            this._dashTimer = setInterval(() => {
                this.dashOff = (this.dashOff - 1.5) % 1000;
                for (const l of Object.values(this.routeLines)) {
                    if (l._path) l._path.style.strokeDashoffset = this.dashOff;
                }
            }, 40);

            this._raf = null;
        }

        get loc() { return LOCATIONS[this.locId]; }

        setLocation(id) {
            if (!LOCATIONS[id]) return;
            this.locId = id;
            const l = this.loc;
            this.map.flyTo(l.center, l.zoom, { duration: 1.2 });
            if (this.running) { this._clearTraffic(); this._spawnTraffic(); }
            this._showAllStations();
            this.onLocationChange(id);
            this._saveState();
        }

        start() {
            if (this.running) return;
            this.running = true;
            this.lastTS = performance.now();
            this._restoreState();
            this._spawnTraffic();
            this._showAllStations();
            this._fetchLiveHospitals();
            this._updateUI();
            this._tick(performance.now());
            this.onLog('info', 'Traffic simulation started');
        }

        stop() {
            this.running = false;
            if (this._raf) { cancelAnimationFrame(this._raf); this._raf = null; }
            this._saveState();
            this.onLog('info', 'Simulation paused');
        }

        destroy() {
            this._saveState();
            this.stop();
            clearInterval(this._dashTimer);
            window.removeEventListener('pagehide', this._onPageHide);
            window.removeEventListener('beforeunload', this._onPageHide);
            this._clearTraffic();
            this._clearAllEVs();
            this._clearAllStationMarkers();
            if (this.bc) this.bc.close();
        }

        /* ─── Show All Station Types ─── */

        _showAllStations() {
            this._showHospitals();
            this._showFireStations();
            this._showPoliceStations();
        }

        _clearAllStationMarkers() {
            this.hospitalMarkers.forEach(m => this.map.removeLayer(m));
            this.hospitalMarkers = [];
            this.fireStationMarkers.forEach(m => this.map.removeLayer(m));
            this.fireStationMarkers = [];
            this.policeStationMarkers.forEach(m => this.map.removeLayer(m));
            this.policeStationMarkers = [];
        }

        /* ─── Dispatch ─── */

        async dispatch(evType, areaId, opts = {}) {
            const area = LOCATIONS[areaId] || this.loc;
            if (areaId && areaId !== this.locId) this.setLocation(areaId);

            const display = EV_DISPLAY[evType] || EV_DISPLAY.ambulance;
            const severity = opts.severity || 'high';

            // ── Determine START and END based on vehicle type ──

            // Incident location (specific originPos or near a random hotspot)
            const hs = area.hotspots[Math.floor(Math.random() * area.hotspots.length)];
            const hasOriginPos = Array.isArray(opts.originPos) && opts.originPos.length === 2;
            const incidentLat = hasOriginPos ? Number(opts.originPos[0]) : (hs.lat + (Math.random() - 0.5) * 0.006);
            const incidentLng = hasOriginPos ? Number(opts.originPos[1]) : (hs.lng + (Math.random() - 0.5) * 0.006);

            let startLat, startLng, endLat, endLng, destinationName;
            let route = null;
            let genaiDecision = null;

            if (evType === 'ambulance' || (evType !== 'fire_engine' && evType !== 'police_car')) {
                // 🚑 Ambulance: Either user-specified hospital or Decision/GenAI Engine decides from live bed data
                startLat = incidentLat;
                startLng = incidentLng;
                genaiDecision = opts.precomputedDecision || await this._requestGenAIRoute(startLat, startLng, area.id, severity, opts);

                if (genaiDecision && genaiDecision.selected_hospital && Array.isArray(genaiDecision.path) && genaiDecision.path.length >= 2) {
                    endLat = genaiDecision.selected_hospital.lat;
                    endLng = genaiDecision.selected_hospital.lng;
                    destinationName = genaiDecision.selected_hospital.name;
                    route = genaiDecision.path;
                } else {
                    const preferred = opts.preferredHospitalId
                        ? this.liveHospitals.find(h => h.id === Number(opts.preferredHospitalId))
                        : null;
                    if (preferred) {
                        endLat = preferred.lat;
                        endLng = preferred.lng;
                        destinationName = preferred.name;
                    } else {
                        const candidates = this._getAvailableHospitalsForArea(area);
                        const bestH = findNearest(incidentLat, incidentLng, candidates);
                        endLat = bestH.lat;
                        endLng = bestH.lng;
                        destinationName = bestH.name;
                    }
                }
            } else if (evType === 'fire_engine') {
                // 🔥 Fire Engine: starts at nearest fire station → goes to fire incident
                const bestFS = findNearest(incidentLat, incidentLng, area.fireStations);
                startLat = bestFS.lat;
                startLng = bestFS.lng;
                endLat = incidentLat;
                endLng = incidentLng;
                destinationName = 'Fire Incident Scene';
            } else {
                // 🚔 Police Car: starts at nearest police station → goes to incident
                const bestPS = findNearest(incidentLat, incidentLng, area.policeStations);
                startLat = bestPS.lat;
                startLng = bestPS.lng;
                endLat = incidentLat;
                endLng = incidentLng;
                destinationName = 'Incident Location';
            }

            // Fetch route if not already generated by GenAI
            if (!route || route.length < 2) {
                try {
                    route = await fetchOSRMRoute(startLat, startLng, endLat, endLng);
                    if (route.length < 3) throw new Error('short');
                } catch (e) {
                    console.warn('OSRM fallback:', e.message);
                    route = fallbackRoute(startLat, startLng, endLat, endLng);
                }
            }

            const id = (genaiDecision && genaiDecision.vehicle_id && !this.evs[genaiDecision.vehicle_id])
                ? genaiDecision.vehicle_id
                : (display.prefix + (++this.evCount));
            const len = pathLength(route);
            const speedMs = evType === 'fire_engine' ? (40 * 1000 / 3600)
                          : evType === 'police_car'  ? (45 * 1000 / 3600)
                          :                            (50 * 1000 / 3600);
            const eta = len / speedMs;

            // Store EV data
            this.evs[id] = {
                id, type: evType, route, len, speedMs, eta,
                progress: 0, status: 'en_route',
                destination: destinationName,
                hospitalId: genaiDecision && genaiDecision.selected_hospital ? genaiDecision.selected_hospital.id : (opts.preferredHospitalId || null),
                manualDestination: Boolean(opts.preferredHospitalId || (genaiDecision && genaiDecision.selection_mode === 'manual')),
                decisionMode: (genaiDecision && genaiDecision.decision_mode) || opts.decisionMode || 'ai_balanced',
                emergencyId: genaiDecision ? genaiDecision.emergency_id : null,
                areaId: area.id,
                severity,
                lastFeedbackTS: 0,
                startPos: route[0], endPos: route[route.length - 1],
                startSimTime: this.simTime,
            };

            this._attachEVLayers(id, this.evs[id], true);

            // Ensure running
            if (!this.running) this.start();

            this.onLog(evType, `${display.emoji} ${display.name} ${id} dispatched → ${destinationName} (${(len / 1000).toFixed(1)} km)`);

            if (genaiDecision) {
                const payload = Object.assign({}, genaiDecision, {
                    vehicleId: id,
                    severity,
                    waypointCount: route.length,
                    routeDistanceM: Math.round(len),
                    routeEtaS: Math.round(eta),
                });
                this.lastGenAI = payload;
                this.onGenAI(payload);
                this.onLog('genai', `🤖 Decision Engine routed ${id} → ${destinationName}: ${genaiDecision.analysis}`);
            }

            this._updateUI();
            this._saveState();

            // Broadcast to other tabs (unless this dispatch came from BroadcastChannel)
            if (this.bc && !opts.fromBroadcast) {
                this.bc.postMessage({
                    type: 'dispatch',
                    evType,
                    areaId: area.id,
                    severity,
                    preferredHospitalId: opts.preferredHospitalId || null,
                    decisionMode: opts.decisionMode || 'ai_balanced',
                    requiredResources: opts.requiredResources || null,
                    precomputed: genaiDecision,
                });
            }

            return { id, destination: destinationName, distance: len, eta, genai: genaiDecision };
        }

        _attachEVLayers(id, ev, fitMap = false) {
            const display = EV_DISPLAY[ev.type] || EV_DISPLAY.ambulance;
            const evColor = EV_COLORS[ev.type] || EV_COLORS.ambulance;
            const pos = interpolatePath(ev.route, ev.progress);

            // EV marker
            ev.marker = L.marker(pos, {
                icon: evIcon(ev.type), zIndexOffset: 1000,
            }).addTo(this.map).bindTooltip(
                `<strong>${display.emoji} ${display.name}</strong><br>ID: ${id}<br>To: ${ev.destination}<br>Distance: ${(ev.len / 1000).toFixed(1)} km`,
                { direction: 'top', offset: [0, -14], className: 'ev-tooltip' }
            );

            // Emergency start marker (pulsing ring)
            ev.startRing = L.circleMarker(ev.route[0], {
                radius: 18, color: evColor.color,
                fillColor: 'transparent', weight: 2, opacity: 0.6, className: 'emergency-ring',
            }).addTo(this.map);

            // Route glow + dashed line
            const color = evColor.color;
            const glow = evColor.glow.replace('0.8', '0.2');

            this.routeGlows[id] = L.polyline(ev.route, {
                color: glow, weight: 18, opacity: 0.7, lineCap: 'round', interactive: false,
            }).addTo(this.map);

            this.routeLines[id] = L.polyline(ev.route, {
                color, weight: 5, opacity: 0.95, dashArray: '14,8', lineCap: 'round', lineJoin: 'round',
            }).addTo(this.map).bindPopup(`
                <div style="font-family:Inter,sans-serif;font-size:13px;min-width:185px;color:#f1f2f6;">
                    <strong style="color:${color};">${display.emoji} ${display.name} Route</strong><br>
                    <span style="color:#a4b0be;">Vehicle:</span> ${id}<br>
                    <span style="color:#a4b0be;">Destination:</span> ${ev.destination}<br>
                    <span style="color:#a4b0be;">Distance:</span> ${(ev.len / 1000).toFixed(2)} km<br>
                    <span style="color:#a4b0be;">Est. Time:</span> ${Math.round(ev.eta)}s
                </div>
            `);

            // Route traffic & corridor signals synchronized to current progress
            this._spawnRouteTraffic(id, ev.route);
            this._spawnCorridorSignals(id, ev.route);
            this._updateRouteTrafficClearing(id, pos);
            this._updateCorridorSignals(id, pos);

            if (fitMap) {
                const bounds = L.latLngBounds(ev.route.map(r => L.latLng(r[0], r[1])));
                this.map.fitBounds(bounds.pad(0.3), { maxZoom: 16, duration: 1.2 });
            }
        }

        _saveState() {
            try {
                const activeEvs = Object.values(this.evs)
                    .filter(ev => ev.status === 'en_route' && ev.progress < 1)
                    .map(ev => ({
                        id: ev.id,
                        type: ev.type,
                        route: ev.route,
                        len: ev.len,
                        speedMs: ev.speedMs,
                        progress: ev.progress,
                        status: ev.status,
                        destination: ev.destination,
                        hospitalId: ev.hospitalId || null,
                        manualDestination: Boolean(ev.manualDestination),
                        decisionMode: ev.decisionMode || 'ai_balanced',
                        emergencyId: ev.emergencyId || null,
                        areaId: ev.areaId || this.locId,
                        severity: ev.severity || 'high',
                        startSimTime: ev.startSimTime || 0,
                    }));

                const payload = {
                    locId: this.locId,
                    simTime: this.simTime,
                    evCount: this.evCount,
                    running: this.running,
                    savedAtMs: Date.now(),
                    activeEvs,
                    lastGenAI: activeEvs.length > 0 ? this.lastGenAI : null,
                };
                localStorage.setItem('evrs_sim_state', JSON.stringify(payload));
            } catch (e) {
                // Ignore storage quota / private mode issues
            }
        }

        _restoreState() {
            try {
                const raw = localStorage.getItem('evrs_sim_state');
                if (!raw) return;
                const state = JSON.parse(raw);
                if (!state || !state.savedAtMs) return;

                const elapsedRealS = Math.max(0, (Date.now() - state.savedAtMs) / 1000);
                // Ignore stale states older than 10 minutes
                if (elapsedRealS > 600) {
                    localStorage.removeItem('evrs_sim_state');
                    return;
                }

                if (state.locId && LOCATIONS[state.locId]) {
                    this.locId = state.locId;
                    this.map.setView(this.loc.center, this.loc.zoom);
                    this.onLocationChange(this.locId);
                }
                if (typeof state.evCount === 'number') this.evCount = Math.max(this.evCount, state.evCount);

                const dtSim = state.running ? (elapsedRealS * this.speedMul) : 0;
                if (typeof state.simTime === 'number') this.simTime = state.simTime + dtSim;

                const savedEvs = Array.isArray(state.activeEvs) ? state.activeEvs : [];
                let restoredAny = false;
                for (const item of savedEvs) {
                    if (!item || !item.id || !Array.isArray(item.route) || item.route.length < 2) continue;
                    if (this.evs[item.id]) continue;

                    const len = item.len || pathLength(item.route);
                    const speedMs = item.speedMs || (50 * 1000 / 3600);
                    const newProgress = item.progress + (speedMs * dtSim) / len;

                    if (newProgress >= 1) {
                        this._sendContinuousFeedback(
                            {
                                id: item.id,
                                emergencyId: item.emergencyId,
                                speedMs,
                                progress: 1,
                                len,
                                startSimTime: item.startSimTime || 0,
                            },
                            item.route[item.route.length - 1],
                            true
                        );
                        continue;
                    }

                    const ev = {
                        id: item.id,
                        type: item.type,
                        route: item.route,
                        len,
                        speedMs,
                        eta: Math.max(0, (1 - newProgress) * len / speedMs),
                        progress: newProgress,
                        status: 'en_route',
                        destination: item.destination,
                        hospitalId: item.hospitalId || null,
                        manualDestination: Boolean(item.manualDestination),
                        decisionMode: item.decisionMode || 'ai_balanced',
                        emergencyId: item.emergencyId || null,
                        areaId: item.areaId || this.locId,
                        severity: item.severity || 'high',
                        lastFeedbackTS: 0,
                        startPos: item.route[0],
                        endPos: item.route[item.route.length - 1],
                        startSimTime: item.startSimTime || 0,
                    };
                    this.evs[ev.id] = ev;
                    this._attachEVLayers(ev.id, ev, !restoredAny);
                    restoredAny = true;
                    this.onLog(ev.type, `Resumed ${ev.id} → ${ev.destination} (${Math.round(ev.progress * 100)}% complete)`);
                }

                if (restoredAny && state.lastGenAI) {
                    this.lastGenAI = state.lastGenAI;
                    this.onGenAI(state.lastGenAI);
                }
                this._saveState();
            } catch (e) {
                console.warn('Could not restore simulation state:', e);
            }
        }

        /* ─── Animation Loop ─── */

        _tick(ts) {
            if (!this.running) return;
            const dtReal = Math.min((ts - this.lastTS) / 1000, 0.1); // cap at 100ms
            this.lastTS = ts;
            const dt = dtReal * this.speedMul;
            this.simTime += dt;

            this._updateTraffic(dt);
            this._updateEVs(dt);

            // Throttle UI updates and persist active EV state
            this._uiAccum += dtReal;
            if (this._uiAccum >= this._uiInterval) {
                this._uiAccum = 0;
                this._updateUI();
                this._saveState();
            }

            this._raf = requestAnimationFrame((t) => this._tick(t));
        }

        /* ─── Traffic Generation ─── */

        _spawnTraffic() {
            const area = this.loc;
            const count = 30 + Math.floor(Math.random() * 15);
            for (let i = 0; i < count; i++) {
                const id = 'tv_' + (++this.trafficCount);
                const pos = randomInBounds(area.bounds);
                const dir = Math.random() * Math.PI * 2;
                const speed = 0.000008 + Math.random() * 0.000012; // degrees/sec
                const marker = L.marker(pos, {
                    icon: trafficIcon(), zIndexOffset: 0, interactive: false,
                }).addTo(this.map);
                this.traffic[id] = { lat: pos[0], lng: pos[1], dir, speed, marker };
            }
        }

        _clearTraffic() {
            for (const v of Object.values(this.traffic)) this.map.removeLayer(v.marker);
            this.traffic = {};
        }

        _updateTraffic(dt) {
            const b = this.loc.bounds;
            const activeEVs = Object.values(this.evs).filter(ev => ev.status === 'en_route');

            for (const v of Object.values(this.traffic)) {
                let yielding = false;
                for (const ev of activeEVs) {
                    const evPos = ev.marker.getLatLng();
                    const dist = haversine(evPos.lat, evPos.lng, v.lat, v.lng);
                    if (dist < 250) {
                        yielding = true;
                        break;
                    }
                }

                if (yielding) {
                    if (!v.cleared) {
                        v.cleared = true;
                        v.pushLat = v.lat + (Math.random() - 0.5) * 0.0015;
                        v.pushLng = v.lng + (Math.random() > 0.5 ? 1 : -1) * 0.0012;
                        v.marker.setLatLng([v.pushLat, v.pushLng]);
                        v.marker.setIcon(routeTrafficIcon(true));
                    }
                } else {
                    if (v.cleared) {
                        v.cleared = false;
                        v.marker.setIcon(trafficIcon());
                    }

                    // Slight random turn
                    v.dir += (Math.random() - 0.5) * 0.3;
                    v.lat += Math.cos(v.dir) * v.speed * dt;
                    v.lng += Math.sin(v.dir) * v.speed * dt;

                    // Bounce off bounds instead of teleporting (prevents visual jumps)
                    if (v.lat < b[0][0]) { v.lat = b[0][0]; v.dir = Math.PI - v.dir; }
                    if (v.lat > b[1][0]) { v.lat = b[1][0]; v.dir = Math.PI - v.dir; }
                    if (v.lng < b[0][1]) { v.lng = b[0][1]; v.dir = -v.dir; }
                    if (v.lng > b[1][1]) { v.lng = b[1][1]; v.dir = -v.dir; }

                    v.marker.setLatLng([v.lat, v.lng]);
                }
            }
        }

        /* ─── Emergency Vehicles ─── */

        _updateEVs(dt) {
            for (const [id, ev] of Object.entries(this.evs)) {
                if (ev.status !== 'en_route') continue;

                // Advance progress
                const distPerSec = ev.speedMs; // meters / sim-second
                ev.progress += (distPerSec * dt) / ev.len;
                ev.eta = Math.max(0, (1 - ev.progress) * ev.len / ev.speedMs);

                if (ev.progress >= 1) {
                    ev.progress = 1;
                    ev.status = 'arrived';
                    ev.eta = 0;
                    const display = EV_DISPLAY[ev.type] || EV_DISPLAY.ambulance;
                    this.onLog('success', `${display.emoji} ${id} arrived at ${ev.destination}`);
                    this._sendContinuousFeedback(ev, ev.route[ev.route.length - 1], true).then(() => {
                        this._fetchLiveHospitals();
                        if (this.bc) {
                            this.bc.postMessage({ type: 'hospital_updated' });
                        }
                    });
                    if (this.bc) {
                        this.bc.postMessage({
                            type: 'ev_arrived',
                            id,
                            emergencyId: ev.emergencyId || null,
                            destination: ev.destination,
                        });
                    }
                    this._saveState();
                    this._updateUI();
                    // Schedule cleanup after 8 seconds
                    setTimeout(() => this._cleanupEV(id), 8000);
                }

                // Update marker position
                const pos = interpolatePath(ev.route, ev.progress);
                ev.marker.setLatLng(pos);

                // Update route traffic clearing AND resumption
                this._updateRouteTrafficClearing(id, pos);

                // Update corridor signals
                this._updateCorridorSignals(id, pos);

                // Continuous feedback loop to Django REST API (~every 4s)
                const nowMs = performance.now();
                if (ev.status === 'en_route' && ev.emergencyId && nowMs - (ev.lastFeedbackTS || 0) >= 4000) {
                    ev.lastFeedbackTS = nowMs;
                    this._sendContinuousFeedback(ev, pos, false);
                }
            }
        }

        _cleanupEV(id) {
            const ev = this.evs[id];
            if (!ev) return;
            // Remove marker
            if (ev.marker) this.map.removeLayer(ev.marker);
            if (ev.startRing) this.map.removeLayer(ev.startRing);
            // Remove route
            if (this.routeLines[id]) { this.map.removeLayer(this.routeLines[id]); delete this.routeLines[id]; }
            if (this.routeGlows[id]) { this.map.removeLayer(this.routeGlows[id]); delete this.routeGlows[id]; }
            // Remove route traffic
            if (this.routeTraffic[id]) {
                for (const rt of this.routeTraffic[id]) this.map.removeLayer(rt.marker);
                delete this.routeTraffic[id];
            }
            // Remove corridor signals
            if (this.signals[id]) {
                for (const s of this.signals[id]) this.map.removeLayer(s.marker);
                delete this.signals[id];
            }
            delete this.evs[id];
            this._saveState();
        }

        _clearHazards() {
            this.hazardMarkers.forEach(m => this.map.removeLayer(m));
            this.hazardMarkers = [];
        }

        _clearAllEVs() {
            for (const id of Object.keys(this.evs)) this._cleanupEV(id);
            this._clearHazards();
            this.lastGenAI = null;
            this._saveState();
            this._updateUI();
        }

        async injectHazardAndReroute() {
            let ev = Object.values(this.evs).find(e => e.status === 'en_route' && e.type === 'ambulance')
                  || Object.values(this.evs).find(e => e.status === 'en_route');
            if (!ev) {
                await this.dispatch('ambulance', this.locId, { severity: 'critical' });
                ev = Object.values(this.evs).find(e => e.status === 'en_route' && e.type === 'ambulance');
            }
            if (!ev || !Array.isArray(ev.route) || ev.route.length < 2) return null;

            const hazProgress = Math.min(0.75, Math.max(0.32, ev.progress + 0.28));
            const hazPos = interpolatePath(ev.route, hazProgress);
            const curPos = interpolatePath(ev.route, ev.progress);

            const hazardMarker = L.marker(hazPos, {
                icon: L.divIcon({
                    className: 'hazard-marker',
                    html: '<div style="width:24px;height:24px;border-radius:50%;background:rgba(255,23,68,0.92);border:2px solid #fff;display:flex;align-items:center;justify-content:center;box-shadow:0 0 18px rgba(255,23,68,0.9);animation:emergency-pulse-orange 1s infinite;font-size:12px;">⚠</div>',
                    iconSize: [24, 24],
                    iconAnchor: [12, 12],
                }),
                zIndexOffset: 950,
            }).addTo(this.map).bindTooltip(
                `<strong>⚠️ Traffic Blockage Ahead</strong><br>Triggering AI Dynamic Reroute`,
                { direction: 'top', offset: [0, -12] }
            );
            this.hazardMarkers.push(hazardMarker);

            let rerouteDecision = null;
            if (ev.emergencyId) {
                try {
                    const res = await fetch('/api/intelligence/pipeline/reroute/', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'X-CSRFToken': this._getCsrfToken(),
                        },
                        body: JSON.stringify({
                            emergency_id: ev.emergencyId,
                            current_lat: curPos[0],
                            current_lng: curPos[1],
                            hazard_lat: hazPos[0],
                            hazard_lng: hazPos[1],
                            decision_mode: ev.decisionMode || 'ai_balanced',
                            reason: 'Accident blockage injected ahead on corridor',
                        }),
                    });
                    if (res.ok) rerouteDecision = await res.json();
                } catch (err) {
                    console.warn('Reroute API failed:', err);
                }
            }

            if (rerouteDecision && Array.isArray(rerouteDecision.path) && rerouteDecision.path.length >= 2) {
                ev.route = rerouteDecision.path;
                ev.len = pathLength(ev.route);
                ev.progress = 0;
                ev.eta = ev.len / ev.speedMs;
                ev.destination = rerouteDecision.selected_hospital ? rerouteDecision.selected_hospital.name : ev.destination;
                ev.hospitalId = rerouteDecision.selected_hospital ? rerouteDecision.selected_hospital.id : ev.hospitalId;

                if (this.routeLines[ev.id]) this.routeLines[ev.id].setLatLngs(ev.route);
                if (this.routeGlows[ev.id]) this.routeGlows[ev.id].setLatLngs(ev.route);
                if (this.routeTraffic[ev.id]) {
                    for (const rt of this.routeTraffic[ev.id]) this.map.removeLayer(rt.marker);
                }
                if (this.signals[ev.id]) {
                    for (const s of this.signals[ev.id]) this.map.removeLayer(s.marker);
                }
                this._spawnRouteTraffic(ev.id, ev.route);
                this._spawnCorridorSignals(ev.id, ev.route);
                this._updateRouteTrafficClearing(ev.id, ev.route[0]);
                this._updateCorridorSignals(ev.id, ev.route[0]);

                const payload = Object.assign({}, rerouteDecision, {
                    vehicleId: ev.id,
                    severity: ev.severity,
                    waypointCount: ev.route.length,
                    routeDistanceM: Math.round(ev.len),
                    routeEtaS: Math.round(ev.eta),
                    decision_mode: 'dynamic_reroute',
                });
                this.lastGenAI = payload;
                this.onGenAI(payload);
                this.onLog('genai', `⚠️ Hazard detected — ${ev.id} dynamically rerouted → ${ev.destination}`);
                this._saveState();
                this._updateUI();
            }
            return rerouteDecision;
        }

        async dispatchMultiUnitWave(areaId, opts = {}) {
            const zone = areaId || this.locId;
            const d1 = await this.dispatch('ambulance', zone, Object.assign({ severity: 'critical', decisionMode: 'ai_balanced' }, opts));
            const d2 = await this.dispatch('ambulance', zone, Object.assign({ severity: 'high', decisionMode: 'max_beds' }, opts));
            await this.dispatch('fire_engine', zone, { severity: 'critical' });
            await this.dispatch('police_car', zone, { severity: 'high' });
            return [d1, d2];
        }

        /* ─── Route Traffic (vehicles that get cleared, then resume) ─── */

        _spawnRouteTraffic(evId, route) {
            const count = Math.max(8, Math.floor(pathLength(route) / 200));
            const vehicles = [];
            for (let i = 0; i < count; i++) {
                const t = (i + 0.5) / count;
                const pos = interpolatePath(route, t);
                // Small perpendicular offset to simulate being in a lane
                const offset = (Math.random() - 0.5) * 0.0008;
                const lat = pos[0] + offset;
                const lng = pos[1] + offset;
                const marker = L.marker([lat, lng], {
                    icon: routeTrafficIcon(false), zIndexOffset: 200, interactive: false,
                }).addTo(this.map);
                vehicles.push({
                    marker, routeProgress: t,
                    lat, lng,
                    origLat: lat, origLng: lng,
                    cleared: false, resumed: false,
                    pushLat: 0, pushLng: 0,
                });
            }
            this.routeTraffic[evId] = vehicles;
        }

        _updateRouteTrafficClearing(evId, evPos) {
            const rts = this.routeTraffic[evId];
            if (!rts) return;
            for (const rt of rts) {
                const dist = haversine(evPos[0], evPos[1], rt.lat, rt.lng);

                if (dist < 250 && !rt.cleared) {
                    // ── CLEAR: push vehicle to the side as EV approaches ──
                    rt.cleared = true;
                    rt.pushLat = rt.origLat + (Math.random() - 0.5) * 0.0015;
                    rt.pushLng = rt.origLng + (Math.random() > 0.5 ? 1 : -1) * 0.0012;
                    rt.lat = rt.pushLat;
                    rt.lng = rt.pushLng;
                    rt.marker.setLatLng([rt.pushLat, rt.pushLng]);
                    rt.marker.setIcon(routeTrafficIcon(true));
                } else if (rt.cleared && !rt.resumed && dist > 400) {
                    // ── RESUME: EV has passed (>400m away), move vehicle back ──
                    rt.resumed = true;
                    rt.lat = rt.origLat;
                    rt.lng = rt.origLng;
                    rt.marker.setLatLng([rt.origLat, rt.origLng]);
                    rt.marker.setIcon(routeTrafficIcon(false));
                }
            }
        }

        /* ─── Corridor Signals ─── */

        _spawnCorridorSignals(evId, route) {
            const len = pathLength(route);
            const interval = 400; // signal every 400m
            const count = Math.max(3, Math.floor(len / interval));
            const sigs = [];
            for (let i = 1; i <= count; i++) {
                const t = i / (count + 1);
                const pos = interpolatePath(route, t);
                const marker = L.marker(pos, {
                    icon: corridorSignalIcon(false), zIndexOffset: 300,
                }).addTo(this.map);
                sigs.push({ lat: pos[0], lng: pos[1], marker, active: false, routeProgress: t });
            }
            this.signals[evId] = sigs;
        }

        _updateCorridorSignals(evId, evPos) {
            const sigs = this.signals[evId];
            if (!sigs) return;
            const ev = this.evs[evId];
            if (!ev) return;
            for (const s of sigs) {
                const dist = haversine(evPos[0], evPos[1], s.lat, s.lng);
                const shouldBeActive = dist < 350 && s.routeProgress >= ev.progress - 0.05;
                if (shouldBeActive && !s.active) {
                    s.active = true;
                    s.marker.setIcon(corridorSignalIcon(true));
                    s.marker.bindTooltip('🟢 Green Corridor — Traffic Cleared', { direction: 'top', offset: [0, -8] });
                } else if (!shouldBeActive && s.active && ev.progress > s.routeProgress + 0.05) {
                    s.active = false;
                    s.marker.setIcon(corridorSignalIcon(false));
                    s.marker.unbindTooltip();
                }
            }
        }

        /* ─── Station Markers ─── */

        _getCsrfToken() {
            const input = document.querySelector('[name=csrfmiddlewaretoken]');
            if (input && input.value) return input.value;
            const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
            return match ? decodeURIComponent(match[1]) : '';
        }

        async _requestGenAIRoute(lat, lng, areaId, severity, opts = {}) {
            try {
                const avgSpeed = this._displaySpeed || 26.5;
                const congestion = clamp((33 - avgSpeed) / 15, 0.1, 0.9);
                const decisionMode = opts.decisionMode || 'ai_balanced';
                const reqResources = Array.isArray(opts.requiredResources) ? opts.requiredResources : null;
                let emergencyType = 'other';
                if (reqResources && reqResources.includes('icu')) emergencyType = 'cardiac';
                else if (reqResources && reqResources.includes('trauma')) emergencyType = 'trauma';
                else if (reqResources && reqResources.includes('burn')) emergencyType = 'fire';
                else if (reqResources === null && (decisionMode === 'ai_balanced' || decisionMode === 'specialty_icu')) {
                    emergencyType = severity === 'critical' ? 'cardiac' : 'other';
                }
                const payload = {
                    origin_lat: lat,
                    origin_lng: lng,
                    area_id: areaId,
                    severity: severity || 'high',
                    emergency_type: emergencyType,
                    decision_mode: decisionMode,
                    traffic_density: Number(congestion.toFixed(2)),
                    avg_speed: Number(avgSpeed.toFixed(1)),
                };
                if (opts.preferredHospitalId) payload.preferred_hospital_id = opts.preferredHospitalId;
                if (reqResources !== null) payload.required_resources = reqResources;

                const res = await fetch('/api/intelligence/genai/decide-route/', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': this._getCsrfToken(),
                    },
                    body: JSON.stringify(payload),
                });
                if (!res.ok) return null;
                const data = await res.json();
                this._fetchLiveHospitals();
                return data;
            } catch (e) {
                console.warn('GenAI route API failed, falling back to local routing:', e.message);
                return null;
            }
        }

        async _sendContinuousFeedback(ev, pos, arrived) {
            if (!ev.emergencyId) return;
            const sigs = this.signals[ev.id] || [];
            const activeCorridors = sigs.filter(s => s.active).length;
            const avgSpeed = this._displaySpeed || 26.5;
            const density = Number(clamp((33 - avgSpeed) / 15, 0.1, 0.9).toFixed(2));
            try {
                await fetch('/api/intelligence/pipeline/feedback/', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': this._getCsrfToken(),
                    },
                    body: JSON.stringify({
                        emergency_id: ev.emergencyId,
                        simulation_step: Math.round(this.simTime),
                        vehicle_lat: pos[0],
                        vehicle_lng: pos[1],
                        vehicle_speed: Number(ev.speedMs.toFixed(2)),
                        traffic_density: density,
                        congestion_level: density,
                        elapsed_time: Number((this.simTime - ev.startSimTime).toFixed(1)),
                        remaining_distance: Number((Math.max(0, 1 - ev.progress) * ev.len).toFixed(1)),
                        signals_in_corridor: activeCorridors,
                        status: arrived ? 'arrived' : 'in_transit',
                    }),
                });
            } catch (e) {
                // Non-blocking feedback
            }
        }

        async _fetchLiveHospitals() {
            try {
                const res = await fetch('/api/hospitals/');
                if (!res.ok) return;
                const data = await res.json();
                if (Array.isArray(data)) {
                    this.liveHospitals = data.map(h => ({
                        id: h.id,
                        name: h.name,
                        lat: h.location_lat,
                        lng: h.location_lng,
                        areaId: h.area_id,
                        availableBeds: h.available_beds,
                        totalBeds: h.total_beds,
                        icuBeds: h.icu_beds_available,
                        hasIcu: h.has_icu,
                        isActive: h.is_active,
                        accepting: h.accepting_emergencies,
                        statusLabel: h.status_label,
                    }));
                    this._showHospitals();
                    this._checkDynamicHospitalReroute();
                }
            } catch (e) {
                // Fallback silently to static location hospitals
            }
        }

        async _checkDynamicHospitalReroute() {
            for (const [id, ev] of Object.entries(this.evs)) {
                if (ev.status !== 'en_route' || !ev.hospitalId || ev._rerouting || ev.manualDestination) continue;
                const h = this.liveHospitals.find(item => item.id === ev.hospitalId);
                if (h && (!h.isActive || !h.accepting || h.availableBeds <= 0)) {
                    ev._rerouting = true;
                    const curPos = interpolatePath(ev.route, ev.progress);
                    const decision = await this._requestGenAIRoute(
                        curPos[0],
                        curPos[1],
                        ev.areaId || this.locId,
                        ev.severity || 'high',
                        { decisionMode: ev.decisionMode || 'ai_balanced' }
                    );
                    if (decision && decision.selected_hospital && Array.isArray(decision.path) && decision.path.length >= 2) {
                        ev.route = decision.path;
                        ev.len = pathLength(ev.route);
                        ev.progress = 0;
                        ev.destination = decision.selected_hospital.name;
                        ev.hospitalId = decision.selected_hospital.id;
                        ev.emergencyId = decision.emergency_id || ev.emergencyId;
                        if (this.routeLines[id]) this.routeLines[id].setLatLngs(ev.route);
                        if (this.routeGlows[id]) this.routeGlows[id].setLatLngs(ev.route);
                        this.onLog('genai', `🔄 Rerouted ${id} → ${ev.destination} (${h.name} diverted/full)`);
                        this.onGenAI(Object.assign({}, decision, {
                            vehicleId: id,
                            waypointCount: ev.route.length,
                            routeDistanceM: Math.round(ev.len),
                            routeEtaS: Math.round(ev.len / ev.speedMs),
                        }));
                    }
                    ev._rerouting = false;
                }
            }
        }

        _getAvailableHospitalsForArea(area) {
            if (this.liveHospitals.length > 0) {
                const accepting = this.liveHospitals.filter(
                    h => h.isActive && h.accepting && h.availableBeds > 0
                );
                const inArea = accepting.filter(h => h.areaId === area.id);
                if (inArea.length > 0) return inArea;
                if (accepting.length > 0) return accepting;
            }
            return area.hospitals;
        }

        _showHospitals() {
            this.hospitalMarkers.forEach(m => this.map.removeLayer(m));
            this.hospitalMarkers = [];

            const displayList = this.liveHospitals.filter(
                h => h.isActive && h.areaId === this.locId
            );
            for (const h of this.loc.hospitals) {
                const already = displayList.some(
                    lh => haversine(lh.lat, lh.lng, h.lat, h.lng) < 1200
                );
                if (!already) displayList.push(h);
            }

            for (const h of displayList) {
                const statusBadge = h.statusLabel
                    ? `<br><span style="font-size:11px;opacity:0.85;">${h.statusLabel} • ${h.availableBeds}/${h.totalBeds} beds</span>`
                    : '';
                const m = L.marker([h.lat, h.lng], {
                    icon: hospitalIcon(), zIndexOffset: 500,
                }).addTo(this.map).bindTooltip(
                    `<strong>🏥 ${h.name}</strong>${statusBadge}`, { direction: 'top', offset: [0, -10], permanent: false }
                );
                this.hospitalMarkers.push(m);
            }
        }

        _showFireStations() {
            this.fireStationMarkers.forEach(m => this.map.removeLayer(m));
            this.fireStationMarkers = [];
            for (const fs of this.loc.fireStations) {
                const m = L.marker([fs.lat, fs.lng], {
                    icon: fireStationIcon(), zIndexOffset: 500,
                }).addTo(this.map).bindTooltip(
                    `<strong>🚒 ${fs.name}</strong>`, { direction: 'top', offset: [0, -10], permanent: false }
                );
                this.fireStationMarkers.push(m);
            }
        }

        _showPoliceStations() {
            this.policeStationMarkers.forEach(m => this.map.removeLayer(m));
            this.policeStationMarkers = [];
            for (const ps of this.loc.policeStations) {
                const m = L.marker([ps.lat, ps.lng], {
                    icon: policeStationIcon(), zIndexOffset: 500,
                }).addTo(this.map).bindTooltip(
                    `<strong>🚔 ${ps.name}</strong>`, { direction: 'top', offset: [0, -10], permanent: false }
                );
                this.policeStationMarkers.push(m);
            }
        }

        /* ─── UI Updates (via callbacks) ─── */

        _updateUI() {
            // Compute stats
            let activeEVs = 0, totalSpeed = 0, sigOverride = 0, totalSigs = 0;
            const emergencies = [];
            const corridors = [];

            for (const [id, ev] of Object.entries(this.evs)) {
                if (ev.status === 'en_route') {
                    activeEVs++;
                    const kmh = (ev.speedMs * 3.6).toFixed(0);
                    emergencies.push({
                        id, type: ev.type, speed: kmh,
                        eta: Math.round(ev.eta), status: ev.status,
                        destination: ev.destination, distance: ev.len,
                        progress: Math.round(ev.progress * 100),
                    });
                }
            }

            for (const [evId, sigs] of Object.entries(this.signals)) {
                totalSigs += sigs.length;
                for (const s of sigs) {
                    if (s.active) {
                        sigOverride++;
                        corridors.push({
                            signalId: `sig_${evId}_${sigs.indexOf(s)}`,
                            vehicleId: evId,
                            active: true,
                        });
                    }
                }
            }

            // Avg traffic speed (simulated) — EMA-smoothed for stable readout
            const trafficCount = Object.keys(this.traffic).length;
            if (!this._avgSpeed) this._avgSpeed = 26.5;
            if (!this._displaySpeed) this._displaySpeed = 26.5;
            // Small random walk on the underlying model (±0.3 instead of ±1.5)
            this._avgSpeed += (Math.random() - 0.5) * 0.3;
            this._avgSpeed = Math.max(20, Math.min(33, this._avgSpeed));
            // Exponential moving average so displayed value transitions smoothly
            const alpha = 0.08; // lower = smoother (0.08 ≈ blends ~12 samples)
            this._displaySpeed += alpha * (this._avgSpeed - this._displaySpeed);
            const avgSpeed = trafficCount > 0 ? this._displaySpeed.toFixed(1) : '0.0';

            this.onStats({
                simTime: Math.round(this.simTime),
                activeEVs,
                avgSpeed,
                signalsOverridden: sigOverride,
                corridorsActive: activeEVs,
                totalSignals: totalSigs,
                totalVehicles: trafficCount + activeEVs,
            });

            this.onEmergencies(emergencies);
            this.onCorridors(corridors);
        }

        /* ─── BroadcastChannel ─── */

        _onBC(data) {
            if (data.type === 'dispatch' && data.evType && data.areaId) {
                this.dispatch(data.evType, data.areaId, {
                    severity: data.severity || 'high',
                    preferredHospitalId: data.preferredHospitalId || null,
                    decisionMode: data.decisionMode || 'ai_balanced',
                    requiredResources: data.requiredResources || null,
                    originPos: data.originPos || null,
                    precomputedDecision: data.precomputed || null,
                    fromBroadcast: true,
                });
            } else if (data.type === 'hospital_updated') {
                this._fetchLiveHospitals();
            }
        }
    }

    /* ─── Export ─── */
    window.EVRSimulation = EVRSimulation;
    window.EVRS_LOCATIONS = LOCATIONS;

})(window);
