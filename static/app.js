// ── State ──────────────────────────────────────────────────────
let ws = null;
let mediaRecorder = null;
let audioChunks = [];
let isRecording = false;
let recordingTimer = null;
let recordingSeconds = 0;
let sessionId = "";
let userId = "";
let peerId = "";
let srcLang = "hi";
let tgtLang = "ta";
let msgCount = 0;
let totalLatency = 0;
let totalStt = 0;
let totalTrans = 0;
let totalTts = 0;
let totalAudioBytes = 0;

// ── Init ──────────────────────────────────────────────────────
window.addEventListener("DOMContentLoaded", async () => {
    // Generate random defaults
    document.getElementById("sessionId").value = "session-" + Math.random().toString(36).substr(2, 6);
    document.getElementById("yourId").value = "user-" + Math.random().toString(36).substr(2, 4);
    document.getElementById("peerId").value = "peer-" + Math.random().toString(36).substr(2, 4);

    // Load languages
    try {
        const resp = await fetch("/api/languages");
        const data = await resp.json();
        const srcSelect = document.getElementById("srcLang");
        const tgtSelect = document.getElementById("tgtLang");

        data.languages.forEach(lang => {
            srcSelect.add(new Option(lang.name, lang.code));
            tgtSelect.add(new Option(lang.name, lang.code));
        });

        // Default: Hindi -> Tamil
        srcSelect.value = "hi";
        tgtSelect.value = "ta";
    } catch (e) {
        console.error("Failed to load languages:", e);
    }
});

// ── Language Handling ─────────────────────────────────────────
function swapLanguages() {
    const src = document.getElementById("srcLang");
    const tgt = document.getElementById("tgtLang");
    const tmp = src.value;
    src.value = tgt.value;
    tgt.value = tmp;
}

document.getElementById("srcLang")?.addEventListener("change", (e) => { srcLang = e.target.value; });
document.getElementById("tgtLang")?.addEventListener("change", (e) => { tgtLang = e.target.value; });

// ── WebSocket Connection ──────────────────────────────────────
function connectSession() {
    sessionId = document.getElementById("sessionId").value.trim();
    userId = document.getElementById("yourId").value.trim();
    peerId = document.getElementById("peerId").value.trim();

    if (!sessionId || !userId || !peerId) {
        alert("Please fill in all fields: Session ID, Your ID, and Peer ID.");
        return;
    }

    setStatus("connecting", "Connecting...");

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws/${sessionId}/${userId}`;

    ws = new WebSocket(wsUrl);

    ws.onopen = () => {
        setStatus("connected", "Connected");
        document.getElementById("recordBtn").disabled = false;
        document.getElementById("chatTitle").textContent = `Session: ${sessionId}`;
        document.getElementById("chatSubtitle").textContent = `${userId} ↔ ${peerId}`;
        addSystemMessage(`Connected to session "${sessionId}"`);
    };

    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        handleWSMessage(data);
    };

    ws.onclose = () => {
        setStatus("disconnected", "Disconnected");
        document.getElementById("recordBtn").disabled = true;
        addSystemMessage("Disconnected from server");
    };

    ws.onerror = (err) => {
        setStatus("disconnected", "Error");
        console.error("WebSocket error:", err);
    };
}

function setStatus(state, text) {
    const dot = document.querySelector(".status-dot");
    const txt = document.querySelector(".status-text");
    dot.className = "status-dot " + state;
    txt.textContent = text;
}

// ── WebSocket Message Handler ─────────────────────────────────
function handleWSMessage(data) {
    switch (data.type) {
        case "status":
            updateProcessingStatus(data.step, data.message);
            break;
        case "stt_result":
            removeProcessingStatus();
            addSystemMessage(`Transcribed (${data.latency_ms.toFixed(0)}ms): "${data.text}"`);
            break;
        case "translation_result":
            addSystemMessage(`Translated (${data.latency_ms.toFixed(0)}ms): "${data.text}"`);
            break;
        case "result":
            removeProcessingStatus();
            addMessage(data);
            updateMetrics(data.metrics);
            break;
        case "error":
            removeProcessingStatus();
            addErrorMessage(data.message);
            break;
        case "pong":
            break;
    }
}

// ── Recording ─────────────────────────────────────────────────
async function toggleRecording() {
    if (isRecording) {
        stopRecording();
    } else {
        startRecording();
    }
}

async function startRecording() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({
            audio: {
                channelCount: 1,
                sampleRate: 16000,
                echoCancellation: true,
                noiseSuppression: true,
            }
        });

        audioChunks = [];
        mediaRecorder = new MediaRecorder(stream, { mimeType: "audio/webm;codecs=opus" });

        mediaRecorder.ondataavailable = (e) => {
            if (e.data.size > 0) audioChunks.push(e.data);
        };

        mediaRecorder.onstop = async () => {
            stream.getTracks().forEach(t => t.stop());

            if (audioChunks.length === 0) return;

            const blob = new Blob(audioChunks, { type: "audio/webm" });
            await sendAudio(blob);
        };

        mediaRecorder.start(100);
        isRecording = true;

        const btn = document.getElementById("recordBtn");
        btn.classList.add("recording");
        document.getElementById("recordIcon").textContent = "⏹";
        document.getElementById("recordText").textContent = "Stop Recording";

        const status = document.getElementById("recordingStatus");
        status.textContent = "Recording...";
        status.classList.add("active");

        recordingSeconds = 0;
        recordingTimer = setInterval(() => {
            recordingSeconds++;
            const mins = Math.floor(recordingSeconds / 60).toString().padStart(2, "0");
            const secs = (recordingSeconds % 60).toString().padStart(2, "0");
            document.getElementById("recordingTimer").textContent = `${mins}:${secs}`;
        }, 1000);

    } catch (err) {
        console.error("Microphone error:", err);
        addErrorMessage("Could not access microphone. Please allow mic permission.");
    }
}

function stopRecording() {
    if (mediaRecorder && mediaRecorder.state !== "inactive") {
        mediaRecorder.stop();
    }
    isRecording = false;

    clearInterval(recordingTimer);
    recordingTimer = null;

    const btn = document.getElementById("recordBtn");
    btn.classList.remove("recording");
    document.getElementById("recordIcon").textContent = "🎤";
    document.getElementById("recordText").textContent = "Hold to Record";

    document.getElementById("recordingStatus").textContent = "Processing...";
    document.getElementById("recordingTimer").textContent = "";
}

async function sendAudio(blob) {
    if (!ws || ws.readyState !== WebSocket.OPEN) {
        addErrorMessage("Not connected to server. Please join a session first.");
        return;
    }

    // Convert to base64
    const reader = new FileReader();
    reader.onloadend = () => {
        const base64 = reader.result.split(",")[1];

        addSenderMessage("🎤 Voice message sent");

        ws.send(JSON.stringify({
            type: "audio",
            audio_b64: base64,
            src_lang: document.getElementById("srcLang").value,
            tgt_lang: document.getElementById("tgtLang").value,
            sender_id: userId,
            receiver_id: peerId,
        }));
    };
    reader.readAsDataURL(blob);
}

// ── Chat UI ───────────────────────────────────────────────────
function addMessage(data) {
    removeWelcome();
    const container = document.getElementById("chatMessages");

    // Sender bubble
    const senderWrapper = createMessageWrapper("sender");
    senderWrapper.innerHTML = `
        <div class="message-bubble">
            <div class="message-text">${escapeHtml(data.original_text)}</div>
            <div class="message-meta">
                <span class="lang-badge">${data.src_lang.toUpperCase()}</span>
                <span class="latency">STT: ${data.metrics.stt_latency_ms.toFixed(0)}ms</span>
                <span>${formatTime()}</span>
            </div>
        </div>
    `;
    container.appendChild(senderWrapper);

    // Receiver bubble
    const receiverWrapper = createMessageWrapper("receiver");
    const audioBlob = base64ToBlob(data.audio_b64, "audio/wav");
    const audioUrl = URL.createObjectURL(audioBlob);

    receiverWrapper.innerHTML = `
        <div class="message-bubble">
            <div class="message-translation">${escapeHtml(data.translated_text)}</div>
            <div class="message-audio">
                <audio controls src="${audioUrl}"></audio>
            </div>
            <div class="message-meta">
                <span class="lang-badge">${data.tgt_lang.toUpperCase()}</span>
                <span class="latency">Total: ${data.metrics.total_latency_ms.toFixed(0)}ms</span>
                <span>${formatTime()}</span>
            </div>
        </div>
    `;
    container.appendChild(receiverWrapper);

    scrollToBottom();
    document.getElementById("recordingStatus").textContent = "Ready";
}

function addSenderMessage(text) {
    removeWelcome();
    const container = document.getElementById("chatMessages");
    const wrapper = createMessageWrapper("sender");
    wrapper.innerHTML = `
        <div class="message-bubble">
            <div class="message-text">${escapeHtml(text)}</div>
            <div class="message-meta">
                <span>${formatTime()}</span>
            </div>
        </div>
    `;
    container.appendChild(wrapper);
    scrollToBottom();
}

function addSystemMessage(text) {
    removeWelcome();
    const container = document.getElementById("chatMessages");
    const div = document.createElement("div");
    div.className = "status-message";
    div.innerHTML = `<span>${escapeHtml(text)}</span>`;
    container.appendChild(div);
    scrollToBottom();
}

function addErrorMessage(text) {
    removeWelcome();
    const container = document.getElementById("chatMessages");
    const div = document.createElement("div");
    div.className = "error-message";
    div.textContent = text;
    container.appendChild(div);
    scrollToBottom();
}

let processingEl = null;
function updateProcessingStatus(step, message) {
    removeProcessingStatus();
    const container = document.getElementById("chatMessages");
    processingEl = document.createElement("div");
    processingEl.className = "status-message";
    processingEl.id = "processingStatus";

    const labels = { stt: "Speech-to-Text", translation: "Translation", tts: "Text-to-Speech" };
    processingEl.innerHTML = `
        <div class="spinner"></div>
        <span>${labels[step] || step}: ${message}</span>
    `;
    container.appendChild(processingEl);
    scrollToBottom();
}

function removeProcessingStatus() {
    const el = document.getElementById("processingStatus");
    if (el) el.remove();
    processingEl = null;
}

function removeWelcome() {
    const welcome = document.querySelector(".welcome-message");
    if (welcome) welcome.remove();
}

function createMessageWrapper(type) {
    const div = document.createElement("div");
    div.className = `message-wrapper ${type}`;
    return div;
}

function scrollToBottom() {
    const container = document.getElementById("chatMessages");
    container.scrollTop = container.scrollHeight;
}

function updateMetrics(m) {
    msgCount++;
    totalLatency += m.total_latency_ms || 0;
    totalStt += m.stt_latency_ms || 0;
    totalTrans += m.translation_latency_ms || 0;
    totalTts += m.tts_latency_ms || 0;

    document.getElementById("metricMessages").textContent = msgCount;
    document.getElementById("metricAvgLatency").textContent = (totalLatency / msgCount).toFixed(0) + "ms";
    document.getElementById("metricStt").textContent = (totalStt / msgCount).toFixed(0) + "ms";
    document.getElementById("metricTrans").textContent = (totalTrans / msgCount).toFixed(0) + "ms";
    document.getElementById("metricTts").textContent = (totalTts / msgCount).toFixed(0) + "ms";
}

// ── Helpers ───────────────────────────────────────────────────
function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

function formatTime() {
    return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function base64ToBlob(b64, mime) {
    const byteChars = atob(b64);
    const byteArr = new Uint8Array(byteChars.length);
    for (let i = 0; i < byteChars.length; i++) {
        byteArr[i] = byteChars.charCodeAt(i);
    }
    return new Blob([byteArr], { type: mime });
}
