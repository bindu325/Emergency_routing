/**
 * WebSocket connection manager for the EVRS dashboard.
 * Connects to Django Channels and handles live simulation updates.
 */

class SimulationWebSocket {
    constructor() {
        this.socket = null;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 10;
        this.reconnectDelay = 2000;
        this.isConnected = false;

        this.statusDot = document.querySelector('.status-dot');
        this.statusText = document.querySelector('.status-text');
        this.liveIndicator = document.getElementById('live-indicator');

        this.connect();
    }

    connect() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const url = `${protocol}//${window.location.host}/ws/simulation/`;

        try {
            this.socket = new WebSocket(url);
            this.socket.onopen = () => this.onOpen();
            this.socket.onclose = (e) => this.onClose(e);
            this.socket.onmessage = (e) => this.onMessage(e);
            this.socket.onerror = (e) => this.onError(e);
        } catch (err) {
            console.warn('WebSocket connection failed:', err.message);
            this.updateStatus(false);
        }
    }

    onOpen() {
        console.log('✅ WebSocket connected');
        this.isConnected = true;
        this.reconnectAttempts = 0;
        this.updateStatus(true);
    }

    onClose(event) {
        console.log('❌ WebSocket disconnected', event.code);
        this.isConnected = false;
        this.updateStatus(false);

        // Auto-reconnect
        if (this.reconnectAttempts < this.maxReconnectAttempts) {
            this.reconnectAttempts++;
            const delay = this.reconnectDelay * this.reconnectAttempts;
            console.log(`Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts})...`);
            setTimeout(() => this.connect(), delay);
        }
    }

    onMessage(event) {
        try {
            const data = JSON.parse(event.data);
            this.handleMessage(data);
        } catch (err) {
            console.error('Failed to parse WebSocket message:', err);
        }
    }

    onError(error) {
        console.warn('WebSocket error:', error);
    }

    handleMessage(data) {
        switch (data.type) {
            case 'connection.established':
                console.log('📡 Connection confirmed:', data.message);
                break;

            case 'simulation.update':
                this.onSimulationUpdate(data);
                break;

            case 'simulation.status':
                this.onSimulationStatus(data);
                break;

            case 'emergency.update':
                this.onEmergencyUpdate(data);
                break;

            case 'pong':
                break;

            default:
                console.log('Unknown message type:', data.type);
        }
    }

    onSimulationUpdate(data) {
        // Update live indicator
        if (this.liveIndicator) {
            this.liveIndicator.style.display = 'flex';
        }

        // Dispatch custom events for other scripts to listen to
        document.dispatchEvent(new CustomEvent('simulation:update', { detail: data }));
    }

    onSimulationStatus(data) {
        document.dispatchEvent(new CustomEvent('simulation:status', { detail: data }));

        if (data.status === 'completed' || data.status === 'failed') {
            if (this.liveIndicator) {
                this.liveIndicator.style.display = 'none';
            }
        }
    }

    onEmergencyUpdate(data) {
        document.dispatchEvent(new CustomEvent('emergency:update', { detail: data }));
    }

    updateStatus(connected) {
        if (this.statusDot) {
            this.statusDot.className = `status-dot ${connected ? 'connected' : 'disconnected'}`;
        }
        if (this.statusText) {
            this.statusText.textContent = connected ? 'Connected' : 'Disconnected';
        }
    }

    send(data) {
        if (this.isConnected && this.socket) {
            this.socket.send(JSON.stringify(data));
        }
    }

    subscribe(emergencyId) {
        this.send({ type: 'subscribe', emergency_id: emergencyId });
    }

    ping() {
        this.send({ type: 'ping' });
    }
}

// Initialize WebSocket connection on page load
const ws = new SimulationWebSocket();

// Keep-alive ping every 30 seconds
setInterval(() => ws.ping(), 30000);
