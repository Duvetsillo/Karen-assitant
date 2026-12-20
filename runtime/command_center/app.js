const byId = id => document.getElementById(id);
const modules = [...document.querySelectorAll("[data-view]")];
const phases = {idle: "En reposo", routing: "Selección de modelo", processing: "Procesando",
  generating: "Generando", memory: "Consulta de memoria", tools: "Resultado de herramienta", error: "Error"};
let selectedNode = "core";
let snapshot;
let freshness;

function openView(view) {
  if (!modules.some(button => button.dataset.view === view)) return false;
  for (const button of modules) {
    if (button.dataset.view === view) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  for (const panel of document.querySelectorAll("[data-panel]")) panel.hidden = panel.id !== view;
  return true;
}

for (const button of modules) button.addEventListener("click", () => {
  openView(button.dataset.view);
  byId("nav-message").textContent = "";
});

const intents = [
  ["finance", /\b(gasto[s]?|finanzas|tarjeta[s]?|consumo[s]?|reembolso[s]?|pago[s]?)\b/],
  ["devices", /\b(dispositivos?|conectados|bluetooth|inventario)\b/],
  ["infra", /\b(servidor(?:es)?|infraestructura|gpu|vram|red|ollama|compute)\b/],
  ["research", /\b(investig(?:a|ar|acion)|fuentes)\b/],
  ["agenda", /\b(agenda|calendario|correo[s]?)\b/],
  ["knowledge", /\b(memoria|obsidian|biblioteca)\b/],
  ["actions", /\b(permisos|guardian|automatizacion(?:es)?|notificaciones|historial)\b/]
];

byId("navigator").addEventListener("submit", event => {
  event.preventDefault();
  const text = byId("query").value.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  const match = intents.find(([, pattern]) => pattern.test(text));
  byId("nav-message").textContent = match && openView(match[0]) ? "" : "Elige un módulo o escribe qué quieres abrir.";
});

byId("compact").addEventListener("click", event => {
  event.currentTarget.setAttribute("aria-pressed", String(document.body.classList.toggle("compact")));
});

byId("fullscreen").addEventListener("click", async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch {
    byId("nav-message").textContent = "Pantalla completa no disponible en esta ventana.";
  }
});
document.addEventListener("fullscreenchange", () => {
  byId("fullscreen").textContent = document.fullscreenElement ? "Salir de pantalla completa" : "Pantalla completa";
});

function validNumber(value, max = Infinity) {
  return Number.isFinite(value) && value >= 0 && value <= max;
}

function render() {
  const telemetry = snapshot?.telemetry;
  const connected = snapshot?.backend === "connected";
  const active = connected && Array.isArray(snapshot.active) ? snapshot.active[0] : null;
  const gateway = telemetry?.gateway === "reachable" ? "Puerto accesible" :
    telemetry?.gateway === "disconnected" ? "No accesible" : "Sin lectura";
  const ollama = telemetry?.ollama === "connected" ? "Responde" :
    telemetry?.ollama === "disconnected" ? "No accesible" : "Sin lectura";
  const core = connected ? "Telemetría disponible" : "Sin lectura";
  const pc = telemetry?.windows;
  const pcState = !pc ? "Sin enlace" : pc.running ? "Ejecutando" : pc.ready && !pc.reason ? "Disponible" : "En espera";
  const pcReasons = {gaming_or_fullscreen:"Modo ocupado o pantalla completa", stream_process_present:"Streaming activo",
    resource_budget:"Recursos insuficientes", user_active:"Sesión en uso", ollama_busy:"Ollama ocupado"};
  const displayReasons = {shell_busy:"Windows reporta ocupado", direct3d_fullscreen:"Direct3D a pantalla completa",
    presentation_mode:"Modo presentación", window_covers_monitor:"Ventana sobre todo el monitor"};
  byId("connection").dataset.connected = String(connected);
  byId("connection").textContent = !snapshot ? "Sin telemetría" : connected ? "Observador conectado" : "Core sin conexión";
  byId("core-state").textContent = core;
  byId("gateway-state").textContent = gateway;
  byId("ollama-state").textContent = ollama;
  byId("pc-state").textContent = pcState;
  const details = {core: "Proxy de inferencia · " + core, gateway: "OpenClaw · " + gateway,
    ollama: "Inferencia local · " + ollama,
    pc: "PC RTX · " + (displayReasons[pc?.metrics?.fullscreen_signal] || pcReasons[pc?.reason] || pcState)};
  byId("node-detail").textContent = details[selectedNode];
  byId("cpu").textContent = validNumber(telemetry?.cpu_percent, 100) ? telemetry.cpu_percent + " %" : "Sin lectura";
  const total = telemetry?.ram_total_bytes;
  const used = telemetry?.ram_used_bytes;
  byId("ram").textContent = validNumber(total) && total > 0 && validNumber(used, total) ?
    (used / 2 ** 30).toFixed(1) + " / " + (total / 2 ** 30).toFixed(1) + " GiB" : "Sin lectura";
  byId("model").textContent = typeof active?.model === "string" ? active.model.slice(0, 70) : "Sin lectura";
  const gpuTotal = pc?.metrics?.vram_total_mib, gpuFree = pc?.metrics?.vram_free_mib, gpuUse = pc?.metrics?.gpu_percent;
  byId("pc-vram").textContent = validNumber(gpuTotal) && gpuTotal > 0 && validNumber(gpuFree,gpuTotal)
    ? gpuFree + " / " + gpuTotal + " MiB libres" + (validNumber(gpuUse,100) ? " · " + gpuUse + " %" : "")
    : "Sin lectura";
  const execution = telemetry?.execution?.schema === 1 ? telemetry.execution : null;
  const devices = execution?.devices;
  byId("devices-empty").hidden = Boolean(devices);
  byId("devices-overview").hidden = !devices;
  for (const state of ["observed", "offline", "stale", "unverified"]) {
    byId("devices-" + state).textContent = validNumber(devices?.[state], 200) ? devices[state] : "Sin lectura";
  }
  byId("execution-empty").hidden = Boolean(execution);
  byId("execution-overview").hidden = !execution;
  for (const key of ["projects", "pending", "completed"]) {
    byId("execution-" + key).textContent = validNumber(execution?.[key]) ? execution[key] : "Sin lectura";
  }
  byId("execution-node").textContent = execution?.revoked ? "Revocado"
    : execution?.guardian === false ? "Guardian no disponible"
    : execution?.node || "Sin nodo conectado";
  // General proxy events never imply a founder identity.
  for (const agent of ["karen", "aqua", "rebecca"]) {
    byId(agent + "-state").textContent = Array.isArray(execution?.active) && execution.active.includes(agent) ? "Ejecutando · " + execution.node
      : execution ? "Sin tarea confirmada" : "Sin enlace de actividad";
  }
  const entries = [];
  if (connected && Array.isArray(snapshot.events)) {
    for (const event of snapshot.events.slice(-6).reverse()) {
      if (!Object.hasOwn(phases, event.state) || !validNumber(event.at, 4.1e9)) continue;
      const item = document.createElement("li");
      const time = new Date(event.at * 1000).toLocaleTimeString("es-DO", {timeZone: "America/Santo_Domingo"});
      item.textContent = time + " · " + phases[event.state];
      entries.push(item);
    }
  }
  byId("activity").replaceChildren(...entries);
  byId("activity-empty").hidden = entries.length > 0;
}

for (const node of document.querySelectorAll("[data-node]")) {
  node.setAttribute("aria-pressed", String(node.dataset.node === selectedNode));
  node.addEventListener("click", () => {
    selectedNode = node.dataset.node;
    for (const other of document.querySelectorAll("[data-node]"))
      other.setAttribute("aria-pressed", String(other === node));
    render();
  });
}

function clearTelemetry() {
  clearTimeout(freshness);
  snapshot = undefined;
  render();
}

const events = new EventSource("/events");
events.addEventListener("snapshot", event => {
  try {
    const value = JSON.parse(event.data);
    if (value?.schema !== 1 || !["connected", "disconnected"].includes(value.backend)) {
      clearTelemetry();
      return;
    }
    snapshot = value;
    render();
    clearTimeout(freshness);
    freshness = setTimeout(clearTelemetry, 6000);
  } catch {
    clearTelemetry();
  }
});
events.addEventListener("error", clearTelemetry);

let microphone;
let audioContext;
let audioFrame;
let micGeneration = 0;
let micRequested = false;

function stopMicrophone(label = "Micrófono apagado") {
  ++micGeneration;
  micRequested = false;
  cancelAnimationFrame(audioFrame);
  microphone?.getTracks().forEach(track => track.stop());
  microphone = undefined;
  if (audioContext) void audioContext.close().catch(() => {});
  audioContext = undefined;
  const canvas = byId("wave");
  canvas.getContext("2d").clearRect(0, 0, canvas.width, canvas.height);
  byId("mic").setAttribute("aria-pressed", "false");
  byId("mic").textContent = "Probar micrófono";
  byId("mic-state").textContent = label;
}

byId("mic").addEventListener("click", async () => {
  if (micRequested) {
    stopMicrophone();
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia || !window.AudioContext) {
    stopMicrophone("Micrófono no disponible en este origen");
    return;
  }
  const generation = ++micGeneration;
  micRequested = true;
  byId("mic").textContent = "Detener prueba";
  byId("mic-state").textContent = "Esperando permiso del navegador";
  try {
    const stream = await navigator.mediaDevices.getUserMedia({audio: true, video: false});
    if (generation !== micGeneration) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    microphone = stream;
    stream.getAudioTracks().forEach(track => track.addEventListener("ended", () => {
      if (generation === micGeneration) stopMicrophone("Micrófono desconectado");
    }));
    const context = new AudioContext();
    audioContext = context;
    await context.resume();
    if (generation !== micGeneration) return;
    const analyser = context.createAnalyser();
    analyser.fftSize = 256;
    context.createMediaStreamSource(stream).connect(analyser);
    const canvas = byId("wave");
    const plot = canvas.getContext("2d");
    const samples = new Uint8Array(analyser.fftSize);
    function draw() {
      analyser.getByteTimeDomainData(samples);
      plot.clearRect(0, 0, canvas.width, canvas.height);
      plot.beginPath();
      for (let i = 0; i < samples.length; i++) {
        const x = i * canvas.width / (samples.length - 1);
        const y = samples[i] * canvas.height / 256;
        if (i === 0) plot.moveTo(x, y);
        else plot.lineTo(x, y);
      }
      plot.strokeStyle = "#75d8de";
      plot.lineWidth = 1.5;
      plot.stroke();
      audioFrame = requestAnimationFrame(draw);
    }
    byId("mic").setAttribute("aria-pressed", "true");
    byId("mic-state").textContent = "Señal local del micrófono";
    draw();
  } catch {
    if (generation === micGeneration) stopMicrophone("Micrófono sin permiso o no disponible");
  }
});

document.addEventListener("visibilitychange", () => { if (document.hidden) stopMicrophone(); });
window.addEventListener("pagehide", event => {
  stopMicrophone();
  if (!event.persisted) events.close();
});
render();
