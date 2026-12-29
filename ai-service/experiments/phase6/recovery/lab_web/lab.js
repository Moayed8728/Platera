"use strict";
const byId = (id) => document.getElementById(id);
const el = Object.fromEntries([
  "evaluation", "kind", "candidate", "version", "text-label", "text-title", "input",
  "photo-controls", "upload", "camera", "capture", "stop-camera", "video", "preview",
  "expected", "expected-ingredient-label", "expected-ingredient", "expected-fields-label",
  "expected-fields", "run", "status", "summary", "detail", "statistics", "history", "export", "reset",
].map((name) => [name, byId(name)]));
const token = document.querySelector('meta[name="platera-lab"]').content;
const options = {
  matching: ["MATCH", "NO_MATCH", "ASK"],
  request: ["PARSED", "NEEDS_CLARIFICATION", "INVALID_INPUT"],
};
const session = [];
let config, stream, photo, previewUrl;

function option(value, label) {
  return new Option(label ?? value, value);
}
function updateExpected() {
  el["expected-ingredient-label"].hidden = !(el.kind.value === "matching" && el.expected.value === "MATCH");
  el["expected-fields-label"].hidden = !(el.kind.value === "request" && el.expected.value);
}
function updateVersion() {
  el.version.textContent = el.candidate.value || "No artifact configured for this task";
  el.run.disabled = !el.candidate.value;
}
function updateTask() {
  const task = el.kind.value;
  el.candidate.replaceChildren(...config.candidates.filter((entry) => entry.kind === task)
    .map((entry) => option(entry.version, entry.name)));
  el.expected.replaceChildren(option("", "Unlabeled trial"), ...(task === "photo"
    ? [...config.photoClasses, "UNKNOWN"] : options[task]).map((value) => option(value)));
  el["text-label"].hidden = task === "photo";
  el["photo-controls"].hidden = task !== "photo";
  el.input.maxLength = task === "matching" ? 160 : 500;
  el["text-title"].textContent = task === "matching" ? "Ingredient or product title" : "Meal request";
  if (task !== "photo") stopCamera();
  updateExpected();
  updateVersion();
}
function stopCamera() {
  stream?.getTracks().forEach((track) => track.stop());
  stream = undefined;
  el.video.srcObject = null;
  el.video.hidden = el.capture.hidden = el["stop-camera"].hidden = true;
  el.camera.disabled = false;
}
function setPhoto(blob) {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  photo = blob;
  previewUrl = blob ? URL.createObjectURL(blob) : undefined;
  if (previewUrl) el.preview.src = previewUrl;
  else el.preview.removeAttribute("src");
  el.preview.hidden = !blob;
}
async function startCamera() {
  el.camera.disabled = true;
  try {
    stream = await navigator.mediaDevices.getUserMedia({video: {facingMode: {ideal: "environment"}}, audio: false});
    if (el.kind.value !== "photo") return stopCamera();
    el.video.srcObject = stream;
    el.video.hidden = el.capture.hidden = el["stop-camera"].hidden = false;
    el.status.textContent = "Camera ready. Capture a photo when the subject is visible.";
  } catch {
    el.status.textContent = "Camera unavailable. Check browser permission or select a JPEG or PNG.";
    stopCamera();
  }
}
function capture() {
  const source = el.video;
  if (!source.videoWidth) return;
  const canvas = document.createElement("canvas");
  const ratio = Math.min(1, 1600 / Math.max(source.videoWidth, source.videoHeight));
  canvas.width = Math.round(source.videoWidth * ratio);
  canvas.height = Math.round(source.videoHeight * ratio);
  canvas.getContext("2d").drawImage(source, 0, 0, canvas.width, canvas.height);
  canvas.toBlob((image) => {
    if (image) { setPhoto(image); stopCamera(); }
  }, "image/jpeg", .88);
}
function encodedPhoto(image) {
  if (!image || !image.size || image.size > 5 * 1024 * 1024) throw new Error("Choose or capture a photo under 5 MiB.");
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",", 2)[1]);
    reader.onerror = reject;
    reader.readAsDataURL(image);
  });
}
function expectedFor(kind) {
  if (!el.expected.value) return null;
  const expected = {outcome: el.expected.value};
  if (kind === "matching" && expected.outcome === "MATCH") expected.candidateId = el["expected-ingredient"].value;
  if (kind === "request" && el["expected-fields"].value.trim()) expected.fields = JSON.parse(el["expected-fields"].value);
  return expected;
}
const abstains = (outcome) => ["NO_MATCH", "ASK", "UNKNOWN", "NEEDS_CLARIFICATION", "INVALID_INPUT"].includes(outcome);
const rejects = (outcome) => ["NO_MATCH", "UNKNOWN"].includes(outcome);
function groupStats() {
  const groups = new Map();
  for (const row of session) {
    const version = row.candidate.version;
    if (!groups.has(version)) groups.set(version, {version, runs: 0, rated: 0, correct: 0, abstained: 0,
      unsupported: 0, unsupportedAccepted: 0, latency: 0});
    const stat = groups.get(version);
    stat.runs++;
    stat.latency += row.inferenceMs;
    if (row.correct !== null) { stat.rated++; if (row.correct) stat.correct++; }
    if (abstains(row.prediction.outcome)) stat.abstained++;
    if (row.expected && rejects(row.expected.outcome)) {
      stat.unsupported++;
      if (!abstains(row.prediction.outcome)) stat.unsupportedAccepted++;
    }
  }
  return Array.from(groups.values(), ({latency, ...group}) => ({...group, meanLatencyMs: latency / group.runs}));
}
function updateHistory() {
  el.statistics.replaceChildren(...groupStats().map((item) => {
    const row = document.createElement("tr");
    for (const value of [item.version, item.runs, `${item.correct}/${item.rated}`, item.abstained,
      `${item.unsupportedAccepted}/${item.unsupported}`, `${item.meanLatencyMs.toFixed(1)} ms`]) {
      const cell = document.createElement("td"); cell.textContent = value; row.append(cell);
    }
    return row;
  }));
  el.history.replaceChildren(...session.slice(-12).reverse().map((item) => {
    const row = document.createElement("li");
    row.textContent = `${item.candidate.name} · ${item.prediction.outcome} · ${item.correct === null ? "unlabeled" : item.correct ? "correct" : "different"}`;
    return row;
  }));
  el.export.disabled = el.reset.disabled = !session.length;
}
async function evaluate(event) {
  event.preventDefault();
  el.run.disabled = true;
  el.kind.disabled = el.candidate.disabled = true;
  try {
    if (session.length >= 500) throw new Error("Export or clear this 500-run session before continuing.");
    const kind = el.kind.value, expected = expectedFor(kind);
    const image = photo;
    const input = kind === "photo" ? await encodedPhoto(image) : el.input.value;
    el.status.textContent = "Running candidate. The first prediction may need to load model weights.";
    const reply = await fetch("/api/evaluate", {method: "POST",
      headers: {"Content-Type": "application/json", "X-Platera-Lab": token},
      body: JSON.stringify({candidate: el.candidate.value, input, expected})});
    const result = await reply.json();
    if (!reply.ok) throw new Error(result.error);
    session.push({...result, input: kind === "photo" ? {kind: "photo", bytes: image.size} : input,
      recordedAt: new Date().toISOString()});
    el.summary.textContent = `${result.prediction.outcome} · ${result.inferenceMs} ms · ${result.correct === null ? "unlabeled" : result.correct ? "correct" : "differs from expected"}`;
    el.detail.textContent = JSON.stringify(result, null, 2);
    el.detail.hidden = false;
    el.status.textContent = "Evaluation recorded.";
    updateHistory();
  } catch (error) { el.status.textContent = error.message || "Evaluation failed."; }
  finally { el.kind.disabled = el.candidate.disabled = false; updateVersion(); }
}
function exportSession() {
  const blob = new Blob([JSON.stringify({scope: "MANUAL_DEVELOPMENT", exportedAt: new Date().toISOString(),
    statistics: groupStats(), runs: session}, null, 2)], {type: "application/json"});
  const url = URL.createObjectURL(blob), link = document.createElement("a");
  link.href = url; link.download = "platera-development-evaluation.json"; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
el.kind.addEventListener("change", updateTask);
el.candidate.addEventListener("change", updateVersion);
el.expected.addEventListener("change", updateExpected);
el.camera.addEventListener("click", startCamera);
el.capture.addEventListener("click", capture);
el["stop-camera"].addEventListener("click", stopCamera);
el.upload.addEventListener("change", () => setPhoto(el.upload.files.item(0)));
el.evaluation.addEventListener("submit", evaluate);
el.export.addEventListener("click", exportSession);
el.reset.addEventListener("click", () => {
  session.length = 0;
  el.detail.hidden = true;
  el.detail.textContent = "";
  el.summary.textContent = "Session cleared.";
  el.status.textContent = "";
  el.input.value = el.upload.value = el["expected-fields"].value = "";
  setPhoto(undefined);
  stopCamera();
  updateHistory();
});
window.addEventListener("pagehide", stopCamera);
el.run.disabled = true;
fetch("/api/config").then((response) => {
  if (!response.ok) throw new Error("Unable to load candidates.");
  return response.json();
}).then((value) => {
  config = value;
  el["expected-ingredient"].replaceChildren(...value.catalog.map((item) => option(item.id, item.name)));
  updateTask();
}).catch((error) => { el.status.textContent = error.message; });
