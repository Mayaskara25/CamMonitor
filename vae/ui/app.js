const videoCanvas = document.getElementById('video-canvas');
const ctx = videoCanvas.getContext('2d');
const streamPlaceholder = document.getElementById('stream-placeholder');
const cameraSelect = document.getElementById('camera-select');
const btnStart = document.getElementById('btn-start');
const btnStop = document.getElementById('btn-stop');
const btnRefresh = document.getElementById('btn-refresh');
const eventLogBody = document.getElementById('event-log-body');
const recBadge = document.getElementById('rec-badge');
const recLabel = document.getElementById('rec-label');
const clockEl = document.getElementById('clock');

const statTotalEvents = document.getElementById('stat-total-events');
const statEntries = document.getElementById('stat-entries');
const statExits = document.getElementById('stat-exits');
const statLoitering = document.getElementById('stat-loitering');

let ws = null;
let currentCameraId = '';
let knownEvents = new Set();
let lastFrameObjectUrl = null;

function tickClock() {
    clockEl.textContent = new Date().toLocaleTimeString();
}

function setRecState(state) {
    // state: 'offline' | 'connecting' | 'live'
    recBadge.classList.toggle('live', state === 'live');
    recLabel.textContent = state === 'live' ? 'LIVE' : state === 'connecting' ? 'CONNECTING' : 'OFFLINE';
}

async function loadCameras() {
    try {
        const response = await fetch('/api/v1/cameras');
        if (!response.ok) throw new Error("Failed to load cameras list");
        const cameras = await response.json();

        const oldVal = cameraSelect.value;

        cameraSelect.innerHTML = '';
        cameraSelect.disabled = cameras.length === 0;

        if (cameras.length === 0) {
            const opt = document.createElement('option');
            opt.value = '';
            opt.textContent = 'No cameras configured';
            cameraSelect.appendChild(opt);
        }

        cameras.forEach(cam => {
            const opt = document.createElement('option');
            opt.value = cam.id;
            opt.textContent = `${cam.name} (${cam.id})`;
            opt.dataset.running = cam.is_running;
            cameraSelect.appendChild(opt);
        });

        if (cameras.some(c => c.id === oldVal)) {
            cameraSelect.value = oldVal;
        }

        updateButtonStates();

        const newVal = cameraSelect.value;
        if (newVal && (newVal !== currentCameraId || !ws || ws.readyState === WebSocket.CLOSED)) {
            currentCameraId = newVal;
            connectWebSocket(currentCameraId);
        }

    } catch (e) {
        console.error(e);
    }
}

function updateButtonStates() {
    const activeOption = cameraSelect.selectedOptions[0];
    if (activeOption && activeOption.value) {
        const isRunning = activeOption.dataset.running === "true";
        btnStart.disabled = isRunning;
        btnStop.disabled = !isRunning;
    } else {
        btnStart.disabled = true;
        btnStop.disabled = true;
    }
}

function connectWebSocket(cameraId) {
    if (ws) {
        ws.close();
    }

    setRecState('connecting');
    streamPlaceholder.style.display = 'flex';
    streamPlaceholder.querySelector('span').textContent = 'Connecting to video stream…';
    streamPlaceholder.querySelector('.spinner').style.display = 'block';

    ctx.clearRect(0, 0, videoCanvas.width, videoCanvas.height);

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/${cameraId}`;

    ws = new WebSocket(wsUrl);
    ws.binaryType = 'arraybuffer';

    ws.onmessage = (event) => {
        streamPlaceholder.style.display = 'none';
        setRecState('live');

        const blob = new Blob([event.data], { type: 'image/jpeg' });
        const objectUrl = URL.createObjectURL(blob);
        const img = new Image();
        img.onload = () => {
            ctx.drawImage(img, 0, 0, videoCanvas.width, videoCanvas.height);
            // Revoke only after the browser has decoded the image; revoking
            // eagerly on every frame here (instead of never) prevents the
            // steady memory growth of one live object URL per frame.
            URL.revokeObjectURL(objectUrl);
        };
        img.src = objectUrl;
    };

    ws.onerror = (err) => {
        console.error("WS stream error:", err);
    };

    ws.onclose = () => {
        const activeOption = cameraSelect.selectedOptions[0];
        if (activeOption && activeOption.dataset.running === "true") {
            setRecState('connecting');
            setTimeout(() => {
                if (cameraSelect.value === cameraId) {
                    connectWebSocket(cameraId);
                }
            }, 1000);
        } else {
            setRecState('offline');
            streamPlaceholder.style.display = 'flex';
            streamPlaceholder.querySelector('span').textContent = 'Camera is offline';
            streamPlaceholder.querySelector('.spinner').style.display = 'none';
        }
    };
}

async function startCamera() {
    const camId = cameraSelect.value;
    if (!camId) return;

    try {
        const response = await fetch(`/api/v1/cameras/${camId}/start`, { method: 'POST' });
        if (response.ok) {
            await loadCameras();
        }
    } catch (e) {
        console.error("Failed to start camera:", e);
    }
}

async function stopCamera() {
    const camId = cameraSelect.value;
    if (!camId) return;

    try {
        const response = await fetch(`/api/v1/cameras/${camId}/stop`, { method: 'POST' });
        if (response.ok) {
            await loadCameras();
        }
    } catch (e) {
        console.error("Failed to stop camera:", e);
    }
}

function formatTime(isoStr) {
    try {
        return new Date(isoStr).toLocaleTimeString();
    } catch (e) {
        return isoStr;
    }
}

async function pollEvents() {
    try {
        const response = await fetch('/api/v1/events?limit=50');
        if (!response.ok) throw new Error("Failed to fetch events");
        const events = await response.json();

        const newEvents = [];
        events.forEach(ev => {
            if (!knownEvents.has(ev.id)) {
                newEvents.push(ev);
                knownEvents.add(ev.id);
            }
        });

        updateStats(events);

        if (events.length === 0) {
            return;
        }

        const emptyRow = eventLogBody.querySelector('.log-empty');
        if (emptyRow) {
            eventLogBody.innerHTML = '';
        }

        newEvents.reverse().forEach(ev => {
            const row = document.createElement('div');
            row.className = `log-row ${ev.event}`;

            const time = document.createElement('span');
            time.className = 'log-time';
            time.textContent = formatTime(ev.timestamp);

            const label = document.createElement('span');
            label.className = 'log-event';
            label.textContent = ev.event.replace('_', ' ');

            const person = document.createElement('span');
            person.className = 'log-person';
            person.textContent = `#${ev.person_id}`;

            const zone = document.createElement('span');
            zone.className = 'log-zone';
            zone.textContent = ev.zone;

            row.append(time, label, person, zone);
            eventLogBody.insertBefore(row, eventLogBody.firstChild);
        });

    } catch (e) {
        console.error("Polling events error:", e);
    }
}

function updateStats(events) {
    let entries = 0;
    let exits = 0;
    let loiters = 0;

    events.forEach(ev => {
        if (ev.event === 'zone_enter') entries++;
        else if (ev.event === 'zone_exit') exits++;
        else if (ev.event === 'loitering') loiters++;
    });

    statTotalEvents.textContent = events.length;
    statEntries.textContent = entries;
    statExits.textContent = exits;
    statLoitering.textContent = loiters;
}

cameraSelect.addEventListener('change', () => {
    currentCameraId = cameraSelect.value;
    updateButtonStates();
    if (currentCameraId) connectWebSocket(currentCameraId);
});

btnStart.addEventListener('click', startCamera);
btnStop.addEventListener('click', stopCamera);
btnRefresh.addEventListener('click', loadCameras);

window.onload = () => {
    setRecState('offline');
    tickClock();
    setInterval(tickClock, 1000);
    loadCameras();
    pollEvents();
    setInterval(pollEvents, 2000);
};
