const videoCanvas = document.getElementById('video-canvas');
const ctx = videoCanvas.getContext('2d');
const streamPlaceholder = document.getElementById('stream-placeholder');
const cameraSelect = document.getElementById('camera-select');
const btnStart = document.getElementById('btn-start');
const btnStop = document.getElementById('btn-stop');
const btnRefresh = document.getElementById('btn-refresh');
const eventLogBody = document.getElementById('event-log-body');

const statTotalEvents = document.getElementById('stat-total-events');
const statEntries = document.getElementById('stat-entries');
const statExits = document.getElementById('stat-exits');
const statLoitering = document.getElementById('stat-loitering');

let ws = null;
let currentCameraId = 'cam_01';
let knownEvents = new Set();

async function loadCameras() {
    try {
        const response = await fetch('/api/v1/cameras');
        if (!response.ok) throw new Error("Failed to load cameras list");
        const cameras = await response.json();
        
        const oldVal = cameraSelect.value;
        
        cameraSelect.innerHTML = '';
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
        if (newVal !== currentCameraId || !ws || ws.readyState === WebSocket.CLOSED) {
            currentCameraId = newVal;
            if (currentCameraId) {
                connectWebSocket(currentCameraId);
            }
        }
        
    } catch (e) {
        console.error(e);
    }
}

function updateButtonStates() {
    const activeOption = cameraSelect.selectedOptions[0];
    if (activeOption) {
        const isRunning = activeOption.dataset.running === "true";
        if (isRunning) {
            btnStart.disabled = true;
            btnStop.disabled = false;
        } else {
            btnStart.disabled = false;
            btnStop.disabled = true;
        }
    }
}

function connectWebSocket(cameraId) {
    if (ws) {
        ws.close();
    }
    
    streamPlaceholder.style.display = 'flex';
    streamPlaceholder.querySelector('span').textContent = 'Connecting to video stream...';
    streamPlaceholder.querySelector('.spinner').style.display = 'block';
    
    ctx.clearRect(0, 0, videoCanvas.width, videoCanvas.height);
    
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/${cameraId}`;
    
    ws = new WebSocket(wsUrl);
    ws.binaryType = 'arraybuffer';
    
    ws.onmessage = (event) => {
        streamPlaceholder.style.display = 'none';
        const blob = new Blob([event.data], { type: 'image/jpeg' });
        const img = new Image();
        img.onload = () => {
            ctx.drawImage(img, 0, 0, videoCanvas.width, videoCanvas.height);
        };
        img.src = URL.createObjectURL(blob);
    };
    
    ws.onerror = (err) => {
        console.error("WS stream error:", err);
    };
    
    ws.onclose = () => {
        const activeOption = cameraSelect.selectedOptions[0];
        if (activeOption && activeOption.dataset.running === "true") {
            setTimeout(() => {
                if (cameraSelect.value === cameraId) {
                    connectWebSocket(cameraId);
                }
            }, 1000);
        } else {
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
        const d = new Date(isoStr);
        return d.toLocaleTimeString();
    } catch(e) {
        return isoStr;
    }
}

async function pollEvents() {
    try {
        const response = await fetch('/api/v1/events?limit=50');
        if (!response.ok) throw new Error("Failed to fetch events");
        const events = await response.json();
        
        let newEvents = [];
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
        
        const emptyRow = eventLogBody.querySelector('.empty-row');
        if (emptyRow) {
            eventLogBody.innerHTML = '';
        }
        
        newEvents.reverse().forEach(ev => {
            const tr = document.createElement('tr');
            
            const tdTime = document.createElement('td');
            tdTime.className = 'timestamp-col';
            tdTime.textContent = formatTime(ev.timestamp);
            
            const tdEvent = document.createElement('td');
            const pill = document.createElement('span');
            pill.className = `event-pill ${ev.event}`;
            pill.textContent = ev.event.replace('_', ' ');
            tdEvent.appendChild(pill);
            
            const tdPerson = document.createElement('td');
            tdPerson.className = 'id-col';
            tdPerson.textContent = `#${ev.person_id}`;
            
            const tdZone = document.createElement('td');
            tdZone.textContent = ev.zone;
            
            tr.appendChild(tdTime);
            tr.appendChild(tdEvent);
            tr.appendChild(tdPerson);
            tr.appendChild(tdZone);
            
            eventLogBody.insertBefore(tr, eventLogBody.firstChild);
        });
        
    } catch (e) {
        console.error("Polling events error:", e);
    }
}

function updateStats(events) {
    let total = events.length;
    let entries = 0;
    let exits = 0;
    let loiters = 0;
    
    events.forEach(ev => {
        if (ev.event === 'zone_enter') entries++;
        else if (ev.event === 'zone_exit') exits++;
        else if (ev.event === 'loitering') loiters++;
    });
    
    statTotalEvents.textContent = total;
    statEntries.textContent = entries;
    statExits.textContent = exits;
    statLoitering.textContent = loiters;
}

cameraSelect.addEventListener('change', () => {
    currentCameraId = cameraSelect.value;
    updateButtonStates();
    connectWebSocket(currentCameraId);
});

btnStart.addEventListener('click', startCamera);
btnStop.addEventListener('click', stopCamera);
btnRefresh.addEventListener('click', loadCameras);

window.onload = () => {
    loadCameras();
    pollEvents();
    setInterval(pollEvents, 2000);
};
