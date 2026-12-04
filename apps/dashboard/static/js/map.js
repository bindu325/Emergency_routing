/**
 * Leaflet.js map initialization and live vehicle tracking.
 */

// Initialize map centered on Koramangala, Bangalore
const map = L.map('live-map', {
    zoomControl: true,
}).setView([12.9352, 77.6245], 14);

// Dark tile layer
L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> &copy; <a href="https://carto.com/">CARTO</a>',
    maxZoom: 19,
}).addTo(map);

// Layer groups for different entity types
const vehicleLayer = L.layerGroup().addTo(map);
const routeLayer = L.layerGroup().addTo(map);
const hospitalLayer = L.layerGroup().addTo(map);
const corridorLayer = L.layerGroup().addTo(map);

// Custom icons
const ambulanceIcon = L.divIcon({
    className: 'ambulance-marker',
    html: '<div style="font-size: 24px; filter: drop-shadow(0 2px 4px rgba(0,0,0,0.5));">🚑</div>',
    iconSize: [32, 32],
    iconAnchor: [16, 16],
});

const hospitalIcon = L.divIcon({
    className: 'hospital-marker',
    html: '<div style="font-size: 20px; filter: drop-shadow(0 2px 4px rgba(0,0,0,0.5));">🏥</div>',
    iconSize: [28, 28],
    iconAnchor: [14, 14],
});

// Track vehicle markers by ID
const vehicleMarkers = {};

/**
 * Update vehicle positions on the map.
 */
function updateVehicles(vehicles) {
    // Clear old markers
    vehicleLayer.clearLayers();

    vehicles.forEach(v => {
        const marker = L.marker([v.lat, v.lng], { icon: ambulanceIcon })
            .bindPopup(`<b>🚑 ${v.id}</b><br>Speed: ${(v.speed * 3.6).toFixed(1)} km/h`);
        vehicleLayer.addLayer(marker);
        vehicleMarkers[v.id] = marker;
    });
}

/**
 * Draw the active route on the map.
 */
function updateRoute(routeGeoJSON) {
    routeLayer.clearLayers();

    if (routeGeoJSON) {
        const routeLine = L.geoJSON(routeGeoJSON, {
            style: {
                color: '#3b82f6',
                weight: 4,
                opacity: 0.8,
                dashArray: '10, 6',
            },
        });
        routeLayer.addLayer(routeLine);
    }
}

/**
 * Highlight green corridor signals.
 */
function updateCorridors(signals) {
    corridorLayer.clearLayers();

    signals.forEach(s => {
        if (s.is_corridor && s.lat && s.lng) {
            const circle = L.circleMarker([s.lat, s.lng], {
                radius: 8,
                color: '#10b981',
                fillColor: '#10b981',
                fillOpacity: 0.6,
                weight: 2,
            }).bindPopup(`🟢 Green Corridor<br>Signal: ${s.id}`);
            corridorLayer.addLayer(circle);
        }
    });
}

// Center map button
document.getElementById('btn-center-map')?.addEventListener('click', () => {
    map.setView([12.9352, 77.6245], 14);
});

// Listen for simulation updates
document.addEventListener('simulation:update', (e) => {
    const data = e.detail;
    if (data.vehicles) updateVehicles(data.vehicles);
    if (data.route) updateRoute(data.route);
    if (data.signals) updateCorridors(data.signals);
});
