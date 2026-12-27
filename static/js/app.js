const CONFIG = { API_BASE: "" };

const $ = (id) => document.getElementById(id);
const show = (el, on = true) => el.classList.toggle("hide", !on);

const esc = (s) =>
  String(s).replace(/[&<>"]/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;"
  }[c]));

function toast(kind, text) {
  const t = document.createElement("div");
  t.className = "t " + kind;
  t.textContent = text;
  $("toasts").appendChild(t);
  setTimeout(() => t.remove(), 4500);
}

function busy(btn, on, label) {
  if (on) {
    btn.dataset.l = btn.innerHTML;
    btn.innerHTML = '<span class="spin"></span>' + (label || "");
    btn.disabled = true;
  } else {
    btn.innerHTML = btn.dataset.l || btn.innerHTML;
  }
}

// FIX: Empty API_BASE uses the same origin as the Flask dashboard.
async function api(path, init = {}) {
  let res;

  try {
    res = await fetch(`${CONFIG.API_BASE}${path}`, init);
  } catch (err) {
    throw new Error(
      "Cannot reach the backend. Start Flask and open the dashboard through http://127.0.0.1:5000."
    );
  }

  if (!res.ok) {
    const message = await res.text().catch(() => "");
    throw new Error(message || `Request failed (${res.status}).`);
  }

  const contentType = res.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    throw new Error(
      "Backend returned a non-JSON response. Check the Flask route and URL."
    );
  }

  return res.json();
}

const post = (path, body) =>
  api(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {})
  });

const chip = (id, s, t) => {
  const e = $(id);
  if (!e) return;
  e.dataset.s = s;
  e.textContent = t;
};

const tm = () => new Date().toLocaleTimeString();

// Don't show a permanent "Backend not configured" warning.
// API requests will display a useful error if Flask is unavailable.
document.querySelectorAll(".status").forEach((e) => {
  e.classList.remove("warn");
  const t = e.querySelector(".sysT");
  if (t && t.textContent === "Backend not configured") {
    t.textContent = "Backend connection pending";
  }
});
let studentNames = {};

async function loadStudentNames() {
  try {
    const r = await api("/api/students");
    const list = Array.isArray(r) ? r : (r.students || []);

    studentNames = {};

    list.forEach((s) => {
      if (s.id) studentNames[s.id] = s.name || s.id;
      if (s.rollNo) studentNames[s.rollNo] = s.name || s.rollNo;
    });
  } catch (e) {
    console.error("Could not load student names:", e);
  }
}

function displayStudent(identity) {
  return studentNames[identity] || identity || "Unknown";
}
const attLine = (r) =>
  typeof r.attendanceRecorded === "boolean"
    ? '<p class="meta">Attendance: <b style="color:' +
      (r.attendanceRecorded ? "var(--ok)" : "var(--warn)") +
      '">' +
      (r.attendanceRecorded ? "recorded" : "not recorded") +
      "</b></p>"
    : '<p class="meta">Attendance status was not reported by the backend.</p>';

// --------------------------------------------------
// IMAGE ANALYSIS
// --------------------------------------------------

let file = null;
let objUrl = null;

const OK = ["image/jpeg", "image/png", "image/webp"];

const fmt = (b) =>
  b > 1e6
    ? (b / 1e6).toFixed(1) + " MB"
    : Math.round(b / 1e3) + " KB";

function pick(f) {
  if (!f) return;

  if (!OK.includes(f.type)) {
    $("imgErr").textContent =
      "Unsupported file. Use JPG, JPEG, PNG or WEBP.";
    chip("imgChip", "err", "Unsupported file");
    toast("err", "Unsupported file. Use JPG, JPEG, PNG or WEBP.");
    return;
  }

  resetImg();

  file = f;
  objUrl = URL.createObjectURL(f);
  $("img").src = objUrl;

  $("fname").textContent = f.name;
  $("fsize").textContent =
    fmt(f.size) + ", " + f.type.split("/")[1].toUpperCase();

  show($("drop"), false);
  show($("imgPrev"));
  $("imgGo").disabled = false;
  chip("imgChip", "idle", "Ready to analyze");
}


function resetImg() {
  if (objUrl) URL.revokeObjectURL(objUrl);

  file = null;
  objUrl = null;

  $("file").value = "";

  // Remove old detection boxes and extracted face thumbnails.
  document.querySelectorAll("#stage .box").forEach((b) => b.remove());
  document.querySelectorAll("#stage .face-crop-preview").forEach((img) => img.remove());

  // Clear the previous result.
  $("imgRes").innerHTML = "";
  show($("imgRes"), false);

  show($("drop"));
  show($("imgPrev"), false);

  $("imgGo").disabled = true;
  $("imgErr").textContent = "";
  chip("imgChip", "idle", "Awaiting image");
}


$("pick").onclick = (e) => {
  e.stopPropagation();
  $("file").click();
};

$("drop").onclick = () => $("file").click();

$("drop").onkeydown = (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    $("file").click();
  }
};

$("replace").onclick = () => $("file").click();
$("file").onchange = (e) => pick(e.target.files[0]);
$("reset").onclick = resetImg;

["dragover", "dragenter"].forEach((ev) => {
  $("drop").addEventListener(ev, (e) => {
    e.preventDefault();
    $("drop").classList.add("over");
  });
});

["dragleave", "drop"].forEach((ev) => {
  $("drop").addEventListener(ev, (e) => {
    e.preventDefault();
    $("drop").classList.remove("over");
  });
});

$("drop").addEventListener("drop", (e) => {
  pick(e.dataTransfer.files[0]);
});

$("imgGo").onclick = async () => {
  if (!file) return;

  const btn = $("imgGo");
  busy(btn, true, "Analyzing...");
  $("imgErr").textContent = "";
  show($("imgRes"), false);
  chip("imgChip", "busy", "Analyzing");

  document.querySelectorAll("#stage .box").forEach((b) => b.remove());

  
  try {
    const fd = new FormData();
    fd.append("image", file, file.name);

    const r = await api("/api/analyze-image", {
      method: "POST",
      body: fd
    });


    const faces = r.faces || [];
    const known = faces.filter((f) => f.identity).length;

    faces.forEach((f) => {
      const b = document.createElement("div");
      b.className = "box" + (f.identity ? "" : " unk");

      if (Array.isArray(f.box) && f.box.length >= 4) {
        b.style.cssText =
          `left:${f.box[0] * 100}%;` +
          `top:${f.box[1] * 100}%;` +
          `width:${f.box[2] * 100}%;` +
          `height:${f.box[3] * 100}%;`;
      }

      b.innerHTML =
       "<span>" + esc(
          f.identity ? displayStudent(f.identity) : "Unknown"
        ) + "</span>";

      $("stage").appendChild(b);
    });

    $("imgRes").innerHTML =
      '<div class="n">' +
      (r.faceCount ?? faces.length) +
      "<span>" +
      ((r.faceCount ?? faces.length) === 1
        ? "face detected"
        : "faces detected") +
      "</span></div>" +
      (faces.length
        ? '<div class="stats"><div><b>' +
          known +
          "</b>Recognized</div><div><b>" +
          (faces.length - known) +
          "</b>Unknown</div></div><ul>" +
          faces.map((f) =>
            
"<li>" +
  (f.faceCrop
    ? '<img class="result-face" src="data:image/jpeg;base64,' +
      esc(f.faceCrop) +
      '" alt="Extracted face">'
    : "") +
  (f.identity
    ? esc(displayStudent(f.identity)) +
      ' <span class="tag ok">Recognized</span>' +
      "<small>Roll No: " + esc(f.identity) + "</small>"
    : 'Not in student database <span class="tag unk">Unknown</span>' +
      "<small>" +
      Math.round((f.confidence || 0) * 100) +
      "%</small>") +
  "</li>"

           )
            .join("") +
          "</ul>"
        : '<p class="meta">No faces found in this image. Try a clearer or closer photo.</p>') +
      attLine(r) +
      '<p class="meta">Analyzed at ' +
      tm() +
      "</p>";

    show($("imgRes"));
    chip(
      "imgChip",
      "ok",
      (r.faceCount ?? faces.length) +
        ((r.faceCount ?? faces.length) === 1
          ? " face found"
          : " faces found")
    );
    toast("ok", (r.faceCount ?? faces.length) + " face(s) detected.");
  } catch (e) {
    $("imgErr").textContent = e.message;
    chip("imgChip", "err", "Analysis failed");
    toast("err", e.message);
  } finally {
    busy(btn, false);
    btn.disabled = !file;
  }
};

// --------------------------------------------------
// VIDEO ANALYSIS
// --------------------------------------------------

let vsrc = null;

const httpUrl = (v) => {
  try {
    return ["http:", "https:"].includes(new URL(v).protocol);
  } catch {
    return false;
  }
};
function isYouTubeUrl(value) {
  try {
    const url = new URL(value);
    const host = url.hostname.toLowerCase();

    return (
      host === "youtube.com" ||
      host.endsWith(".youtube.com") ||
      host === "youtu.be"
    );
  } catch {
    return false;
  }
}

function endLoad() {
  const b = $("vLoad");
  busy(b, false);
  b.disabled = false;
}

function vReset() {
  show($("vAlert"), false);
  show($("vWrap"), false);
  show($("vEmpty"));
  show($("vRes"), false);
  $("vRes").innerHTML = "";

  $("vMeta").textContent = "";
  $("vGo").disabled = true;
  vsrc = null;

  $("vid").removeAttribute("src");
  $("vHint").textContent =
    "Load the video first. Analyze Video unlocks once the preview is ready.";

  chip("vChip", "idle", "Awaiting URL");
}

$("vLoad").onclick = loadVideo;

$("vurl").onkeydown = (e) => {
  if (e.key === "Enter") loadVideo();
};


function loadVideo() {
  const v = $("vurl").value.trim();
  vReset();

  const bad = !httpUrl(v);
  $("vurl").classList.toggle("bad", bad);
  $("vErr").textContent = bad
    ? "Enter a full http(s) video URL."
    : "";

  if (bad) {
    chip("vChip", "err", "Invalid URL");
    return;
  }

  vsrc = v;
  show($("vEmpty"), false);
  show($("vWrap"), true);
  show($("vAlert"), false);

  // YouTube pages cannot be previewed using a normal HTML video element.
  // The backend must download the video before analyzing it.
  if (isYouTubeUrl(v)) {
    endLoad();

    $("vid").pause();
    $("vid").removeAttribute("src");
    $("vid").load();

    $("vMeta").textContent =
      "YouTube link detected. Browser preview is not available.";

    $("vGo").disabled = false;
    $("vHint").textContent =
      "YouTube link accepted. Click Analyze Video to process it.";

    chip("vChip", "idle", "YouTube link ready");
    toast("ok", "YouTube link accepted. You can analyze it now.");
    return;
  }

  // Normal direct video URL
  chip("vChip", "busy", "Loading video");
  busy($("vLoad"), true, "Loading...");

  $("vid").src = v;
  $("vid").load();
}


$("vid").onloadedmetadata = (e) => {
  const v = e.target;
  endLoad();

  $("vMeta").textContent =
    Math.round(v.duration) +
    " s, " +
    v.videoWidth +
    "×" +
    v.videoHeight;

  $("vGo").disabled = false;
  $("vHint").textContent =
    "Preview ready. You can analyze this video now.";

  chip("vChip", "idle", "Loaded");
};


$("vid").onerror = () => {
  if (!vsrc) return;

  endLoad();

  // A YouTube link is handled by the backend, not browser preview.
  if (isYouTubeUrl(vsrc)) {
    $("vGo").disabled = false;
    $("vHint").textContent =
      "YouTube link accepted. Click Analyze Video.";
    chip("vChip", "idle", "YouTube link ready");
    return;
  }

  show($("vWrap"), false);

  $("vAlert").querySelector("span").textContent =
    "This video cannot be previewed. Try a direct MP4/WebM link or check whether the URL is accessible.";

  show($("vAlert"));
  $("vGo").disabled = true;
  chip("vChip", "err", "Can't load video");
};


$("vGo").onclick = async () => {
  $("vRes").innerHTML = "";
  if (!vsrc) return;

  const btn = $("vGo");
  busy(btn, true, "Analyzing...");
  show($("vBar"));
  show($("vRes"), false);
  show($("vAlert"), false);
  chip("vChip", "busy", "Analyzing");

  try {
    const r = await post("/api/analyze-video", { url: vsrc });

    const ids = r.identities || [];
    const faces = r.recognizedFaces || [];

$("vRes").innerHTML =
  '<div class="n">' +
  (r.uniqueFaces ?? ids.length) +
  "<span>unique " +
  ((r.uniqueFaces ?? ids.length) === 1 ? "face" : "faces") +
  " in " +
  (r.framesProcessed ?? 0) +
  " frames</span></div>" +

  (faces.length
    ? '<ul class="video-recognized-list">' +
      faces.map((f) =>
        "<li>" +
          (f.faceCrop
            ? '<img class="result-face" src="data:image/jpeg;base64,' +
              esc(f.faceCrop) +
              '" alt="Extracted face of ' +
              esc(displayStudent(f.identity)) +
              '">'
            : "") +
          '<div class="video-face-info">' +
            "<b>" + esc(displayStudent(f.identity)) + "</b>" +
            ' <span class="tag ok">Recognized</span>' +
            "<small>Roll No: " + esc(f.identity) + "</small>" +
          "</div>" +
        "</li>"
      ).join("") +
      "</ul>"
    : '<p class="meta">No registered students recognized.</p>') +

  attLine(r) +
  '<p class="meta">Completed at ' + tm() + "</p>";

show($("vRes"));

    show($("vRes"));
    chip("vChip", "ok", "Analysis complete");
    toast("ok", "Video analysis complete.");
  } catch (e) {
    $("vAlert").querySelector("span").textContent = e.message;
    show($("vAlert"));
    chip("vChip", "err", "Analysis failed");
    toast("err", e.message);
  } finally {
    busy(btn, false);
    btn.disabled = !vsrc;
    show($("vBar"), false);
  }
};

// --------------------------------------------------
// CAMERA CONTROLS
// --------------------------------------------------

let mode = "url";
let cstate = "disconnected";
let monitoring = false;
let poll = null;
let hls = null;
let clock = null;
let connAt = null;

document.querySelectorAll(".tabs button").forEach((b) => {
  b.onclick = () => {
    mode = b.dataset.m;

    document.querySelectorAll(".tabs button").forEach((x) => {
      x.setAttribute("aria-selected", x === b);
    });

    show($("mUrl"), mode === "url");
    show($("mIp"), mode === "ip");
    $("cErr").textContent = "";

    $("cConn").textContent =
      mode === "url" ? "Connect Camera" : "Configure IP Camera";
  };
});

const EMPTY = {
  disconnected: [
    "NO SIGNAL",
    "Connect a camera to see the live feed.",
    "off"
  ],
  connecting: [
    "CONNECTING",
    "Waiting for the backend to open the stream.",
    "cam"
  ],
  connected: [
    "CONNECTED, NO VIDEO YET",
    "The backend did not return a playback URL.",
    "cam"
  ]
};

function setCam(s) {
  const prev = cstate;

  cstate = s.state || "disconnected";
  monitoring = !!s.monitoring;

  if (cstate === "connected" && prev !== "connected") {
    connAt = tm();
  }

  const c = monitoring
    ? ["rec", "Monitoring"]
    : cstate === "connected"
      ? ["ok", "Connected"]
      : cstate === "connecting"
        ? ["busy", "Connecting"]
        : ["idle", "Offline"];

  chip("cChip", c[0], c[1]);

  const live = cstate === "connected" && s.playbackUrl;

  show($("cWrap"), !!live);
  show($("cEmpty"), !live);

  const em = EMPTY[cstate] || EMPTY.disconnected;

  $("cEt").textContent = em[0];
  $("cEs").textContent = em[1];
  $("cEi").innerHTML = '<use href="#' + em[2] + '"/>';
  show($("cBar"), cstate === "connecting");

  if (live && $("cvid").dataset.src !== s.playbackUrl) {
    attach(s.playbackUrl);
  }

  if (!live) detach();

  $("cRec").classList.toggle("rec", monitoring);
  $("cRec").lastChild.textContent = monitoring ? "Monitoring" : "Live";

  clearInterval(clock);

  if (live) {
    const t = () => {
      $("cClock").textContent = new Date().toLocaleString();
    };
    t();
    clock = setInterval(t, 1000);
  }

  const info = [
    connAt && "Connected at " + connAt,
    s.resolution,
    s.fps && s.fps + " fps"
  ].filter(Boolean);

  $("cInfo").textContent = info.join(", ");
  show($("cInfo"), !!(live && info.length));

  $("cStart").disabled = cstate !== "connected" || monitoring;
  $("cStop").disabled = !monitoring;

  clearInterval(poll);

  if (cstate === "connected") {
    poll = setInterval(() => {
      api("/api/camera/status").then(setCam).catch(() => {});
    }, 3000);
  }
}

function attach(url) {
  const v = $("cvid");
  v.dataset.src = url;

  if (v.canPlayType("application/vnd.apple.mpegurl")) {
    v.src = url;
    return;
  }

  const run = () => {
    if (window.Hls && Hls.isSupported()) {
      hls = new Hls();
      hls.loadSource(url);
      hls.attachMedia(v);
    } else {
      toast("err", "This browser can't play HLS.");
    }
  };

  if (window.Hls) return run();

  const s = document.createElement("script");
  s.src = "https://cdn.jsdelivr.net/npm/hls.js@1.5.17/dist/hls.min.js";
  s.onload = run;
  s.onerror = () => toast("err", "Could not load the HLS player.");
  document.head.appendChild(s);
}

function detach() {
  if (hls) {
    hls.destroy();
    hls = null;
  }

  const v = $("cvid");
  v.removeAttribute("src");
  delete v.dataset.src;
}

const ipRe =
  /^((25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(25[0-5]|2[0-4]\d|1?\d?\d)$/;

$("cConn").onclick = async () => {
  let body;
  let msg = "";

  if (mode === "url") {
    const u = $("curl").value.trim();

    if (!/^(rtsp|rtsps|rtmp|http|https):\/\/\S+$/i.test(u)) {
      msg = "Enter a stream URL such as rtsp://camera-address:554/stream.";
    } else if (/\/\/[^/]*@/.test(u)) {
      msg = "Remove credentials from the URL. Store them on the backend.";
    }

    body = { streamUrl: u };
  } else {
    const ip = $("cip").value.trim();
    const port = $("cport").value.trim();

    if (!ipRe.test(ip)) {
      msg = "Enter a valid IPv4 address, e.g. 192.168.1.20.";
    } else if (port && !(+port >= 1 && +port <= 65535)) {
      msg = "Port must be between 1 and 65535.";
    }

    body = {
      ip,
      port,
      path: $("cpath").value.trim()
    };
  }

  $("cErr").textContent = msg;
  if (msg) return;

  const btn = $("cConn");
  setCam({ state: "connecting" });
  busy(btn, true, "Connecting...");

  try {
    setCam(await post("/api/camera/connect", body));
    toast("ok", "Camera request sent to backend.");
  } catch (e) {
    setCam({ state: "disconnected" });
    $("cErr").textContent = e.message;
    chip("cChip", "err", "Connection failed");
    toast("err", e.message);
  } finally {
    busy(btn, false);
    btn.disabled = false;
  }
};

async function cmd(path, ok) {
  $("cStart").disabled = true;
  $("cStop").disabled = true;
  $("cErr").textContent = "";

  try {
    setCam(await post(path));
    toast("ok", ok);
  } catch (e) {
    $("cErr").textContent = e.message;
    toast("err", e.message);

    setCam({
      state: cstate,
      monitoring,
      playbackUrl: $("cvid").dataset.src
    });
  }
}

$("cStart").onclick = () =>
  cmd("/api/camera/start", "Monitoring started.");

$("cStop").onclick = () =>
  cmd("/api/camera/stop", "Monitoring stopped.");

// --------------------------------------------------
// REGISTERED STUDENTS
// --------------------------------------------------

let studs = [];
let shown = [];
let selKey = null;
let actIdx = -1;

const ini = (n) =>
  String(n || "?")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((x) => x[0] || "")
    .join("")
    .toUpperCase() || "?";

const imgUrl = (u) => {
  u = String(u || "");
  if (!u) return "";

  if (/^(https?:|data:image\/|blob:)/i.test(u)) return u;

  return CONFIG.API_BASE + (u[0] === "/" ? "" : "/") + u;
};

const imgList = (s) =>
  [].concat(s.images || [], s.imageUrl || [], s.image || [])
    .map(imgUrl)
    .filter(Boolean);

function avatar(s, cls) {
  const w = document.createElement("span");
  w.className = "av" + (cls ? " " + cls : "");

  const u = imgList(s)[0];

  if (u) {
    const i = document.createElement("img");
    i.alt = "";
    i.loading = "lazy";
    i.src = u;
    i.onerror = () => {
      i.remove();
      w.textContent = ini(s.name);
    };
    w.appendChild(i);
  } else {
    w.textContent = ini(s.name);
  }

  return w;
}

function setCur(s) {
  const c = $("ddCur");
  c.textContent = "";
  c.classList.toggle("ph", !s);

  if (!s) {
    c.textContent = studs.length
      ? "Select a student (" + studs.length + " registered)"
      : "No registered students";
    return;
  }

  c.appendChild(avatar(s, "sm"));
  c.appendChild(document.createTextNode(s.name));
}

function openDD(on) {
  show($("ddMenu"), on);
  $("ddBtn").setAttribute("aria-expanded", on);

  if (on) {
    $("ddQ").value = "";
    renderList();
    $("ddQ").focus();
  }
}

function setAct(i) {
  if (!shown.length) {
    actIdx = -1;
    return;
  }

  actIdx = (i + shown.length) % shown.length;

  $("ddList").querySelectorAll("li").forEach((li, n) => {
    li.classList.toggle("act", n === actIdx);
  });

  const li = $("ddList").children[actIdx];
  if (li) {
    li.scrollIntoView({ block: "nearest" });
    $("ddQ").setAttribute("aria-activedescendant", li.id);
  }
}

function renderList() {
  const q = $("ddQ").value.trim().toLowerCase();
  const ul = $("ddList");
  ul.textContent = "";

  shown = studs.filter((s) =>
    [s.name, s.id, s.rollNo].join(" ").toLowerCase().includes(q)
  );

  if (!shown.length) {
    const li = document.createElement("li");
    li.className = "none";
    li.textContent = studs.length
      ? "No students match your search."
      : "No registered students yet.";
    ul.appendChild(li);
    actIdx = -1;
    return;
  }

  shown.forEach((s, n) => {
    const li = document.createElement("li");
    li.id = "opt" + n;
    li.setAttribute("role", "option");
    li.setAttribute("aria-selected", s._k === selKey);

    const t = document.createElement("div");
    const b = document.createElement("b");
    const sm = document.createElement("small");

    b.textContent = s.name;
    sm.textContent = [
      s.rollNo,
      s.id != null && "ID " + s.id
    ].filter(Boolean).join(" · ");

    t.append(b);
    if (sm.textContent) t.append(sm);

    li.append(avatar(s), t);

    li.onmousedown = (e) => {
      e.preventDefault();
      choose(s);
    };

    li.onmousemove = () => {
      if (actIdx !== n) setAct(n);
    };

    ul.appendChild(li);
  });

  setAct(Math.max(0, shown.findIndex((s) => s._k === selKey)));
}

function choose(s) {
  selKey = s._k;
  setCur(s);
  openDD(false);
  $("ddBtn").focus();
  showStudent(s);
}

function showStudent(s) {
  const v = $("regView");
  const imgs = imgList(s);
  v.textContent = "";

  const big = document.createElement("div");
  big.className = "big";

  const setBig = (u) => {
    big.textContent = "";

    if (!u) {
      big.textContent = ini(s.name);
      return;
    }

    const i = document.createElement("img");
    i.alt = "Registered face of " + s.name;
    i.src = u;
    i.onerror = () => {
      big.textContent = ini(s.name);
    };
    big.appendChild(i);
  };

  setBig(imgs[0]);

  const info = document.createElement("div");
  info.className = "info";

  const h = document.createElement("h4");
  h.textContent = s.name;
  info.appendChild(h);

  [
    ["ID", s.id],
    ["Roll no.", s.rollNo],
    [
      "Registered",
      s.registeredAt && new Date(s.registeredAt).toLocaleDateString()
    ],
    ["Images stored", imgs.length]
  ].forEach(([k, val]) => {
    if (val == null || val === "" || val === "Invalid Date") return;

    const p = document.createElement("p");
    const b = document.createElement("b");
    b.textContent = val;
    p.append(k + ": ", b);
    info.appendChild(p);
  });

  if (imgs.length > 1) {
    const alts = document.createElement("div");
    alts.className = "alts";

    imgs.forEach((u, n) => {
      const b = document.createElement("button");
      b.type = "button";
      b.setAttribute("aria-label", "Show image " + (n + 1));
      b.setAttribute("aria-current", n === 0);

      const i = document.createElement("img");
      i.alt = "";
      i.loading = "lazy";
      i.src = u;
      b.appendChild(i);

      b.onclick = () => {
        setBig(u);
        alts.querySelectorAll("button").forEach((x) => {
          x.setAttribute("aria-current", x === b);
        });
      };

      alts.appendChild(b);
    });

    info.appendChild(alts);
  }

  v.append(big, info);
  show(v);
}

async function loadStudents() {
  const rb = $("regReload");
  busy(rb, true, "Loading...");
  $("regErr").textContent = "";
  chip("regChip", "busy", "Loading");

  $("ddBtn").disabled = true;
  openDD(false);

  try {
    const r = await api("/api/students");
    const list = Array.isArray(r) ? r : (r.students || []);

    studs = list.map((s, i) => ({
      ...s,
      name: s.name || "Unnamed student",
      _k: String(s.id ?? s.rollNo ?? i)
    }));

    const keep = studs.find((s) => s._k === selKey);

    if (!keep) {
      selKey = null;
      show($("regView"), false);
    }

    setCur(keep || null);
    $("ddBtn").disabled = !studs.length;

    chip(
      "regChip",
      "ok",
      studs.length + (studs.length === 1 ? " student" : " students")
    );
  } catch (e) {
    studs = [];
    selKey = null;
    show($("regView"), false);
    setCur(null);
    $("ddCur").textContent = "Could not load students";

    $("regErr").textContent = e.message;
    chip("regChip", "err", "Load failed");
  } finally {
    busy(rb, false);
    rb.disabled = false;
  }
}

$("ddBtn").onclick = () =>
  openDD($("ddMenu").classList.contains("hide"));

$("ddBtn").onkeydown = (e) => {
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    openDD(true);
  }
};

$("ddQ").oninput = renderList;

$("ddMenu").onkeydown = (e) => {
  if (e.key === "ArrowDown") {
    e.preventDefault();
    setAct(actIdx + 1);
  } else if (e.key === "ArrowUp") {
    e.preventDefault();
    setAct(actIdx - 1);
  } else if (e.key === "Enter") {
    e.preventDefault();
    if (shown[actIdx]) choose(shown[actIdx]);
  } else if (e.key === "Escape") {
    openDD(false);
    $("ddBtn").focus();
  } else if (e.key === "Tab") {
    openDD(false);
  }
};

document.addEventListener("click", (e) => {
  if (!$("dd").contains(e.target)) openDD(false);
});

$("regReload").onclick = loadStudents;
loadStudents();
loadStudentNames();

// --------------------------------------------------
// ADD STUDENT
// --------------------------------------------------

const IMG_RE = /\.(jpe?g|png|webp)$/i;

let addFiles = [];
let thumbUrls = [];

function clearThumbs() {
  thumbUrls.forEach((u) => URL.revokeObjectURL(u));
  thumbUrls = [];
  $("fldThumbs").textContent = "";
}

function resetAdd() {
  addFiles = [];
  clearThumbs();

  $("fldIn").value = "";
  $("fldInfo").textContent = "No folder chosen";

  $("stName").value = "";
  $("stRoll").value = "";
  $("stName").classList.remove("bad");
  $("addErr").textContent = "";
  $("addGo").disabled = true;
}

function toggleAdd(on) {
  show($("addPanel"), on);
  $("addToggle").setAttribute("aria-expanded", on);

  if (on) {
    openDD(false);
    $("addPanel").scrollIntoView({
      block: "nearest",
      behavior: "smooth"
    });
  } else {
    resetAdd();
  }
}

$("addToggle").onclick = () =>
  toggleAdd($("addPanel").classList.contains("hide"));

$("addCancel").onclick = () => toggleAdd(false);
$("fldPick").onclick = () => $("fldIn").click();

$("fldIn").onchange = (e) => {
  const all = [...e.target.files];

  clearThumbs();
  $("addErr").textContent = "";

  addFiles = all.filter((f) => IMG_RE.test(f.name));

  const skipped = all.length - addFiles.length;

  if (!all.length) {
    $("fldInfo").textContent = "No folder chosen";
    $("addGo").disabled = true;
    return;
  }

  const folder =
    ((all[0].webkitRelativePath || "").split("/")[0]) || "";

  $("fldInfo").textContent =
    (folder ? folder + ": " : "") +
    addFiles.length +
    (addFiles.length === 1 ? " image" : " images") +
    (skipped
      ? " (" + skipped + " other " +
        (skipped === 1 ? "file" : "files") + " skipped)"
      : "");

  if (!addFiles.length) {
    $("addErr").textContent =
      "No JPG, PNG or WEBP images found in that folder.";
    $("addGo").disabled = true;
    return;
  }

  if (! $("stName").value.trim() && folder) {
    $("stName").value = folder.replace(/[_-]+/g, " ").trim();
  }

  addFiles.slice(0, 12).forEach((f) => {
    const u = URL.createObjectURL(f);
    thumbUrls.push(u);

    const i = document.createElement("img");
    i.alt = "";
    i.src = u;
    $("fldThumbs").appendChild(i);
  });

  if (addFiles.length > 12) {
    const m = document.createElement("span");
    m.textContent = "+" + (addFiles.length - 12);
    $("fldThumbs").appendChild(m);
  }

  $("addGo").disabled = false;
};

$("addGo").onclick = async () => {
  const name = $("stName").value.trim();
  const roll = $("stRoll").value.trim();

  $("stName").classList.toggle("bad", !name);

  if (!name) {
    $("addErr").textContent = "Enter the student's name.";
    return;
  }

  if (!addFiles.length) {
    $("addErr").textContent =
      "Choose a folder with at least one image.";
    return;
  }

  const btn = $("addGo");
  busy(btn, true, "Uploading...");
  $("addErr").textContent = "";
  chip("regChip", "busy", "Uploading");

  
try {
  const fd = new FormData();

  if (!roll) {
    throw new Error("Please enter the student's ID or roll number.");
  }

  fd.append("id", roll);
  fd.append("rollNo", roll);
  fd.append("name", name);
  fd.append("image", addFiles[0], addFiles[0].name);


    const r = await api("/api/students", {
      method: "POST",
      body: fd
    });

    const made = r && (r.student || r);

    toast(
      "ok",
      name + " was added with " + addFiles.length +
      (addFiles.length === 1 ? " image." : " images.")
    );

    if (made && (made.id != null || made.rollNo != null)) {
      selKey = String(made.id ?? made.rollNo);
    }

    resetAdd();
    toggleAdd(false);

    await loadStudents();

    const added = studs.find((x) => x._k === selKey);

    if (added) {
      setCur(added);
      showStudent(added);
    }
  } catch (e) {
    $("addErr").textContent = e.message;
    chip("regChip", "err", "Upload failed");
    toast("err", e.message);
  } finally {
    busy(btn, false);
    btn.disabled = !addFiles.length;
  }
};

// --------------------------------------------------
// CLEANUP
// --------------------------------------------------

addEventListener("pagehide", () => {
  clearInterval(poll);
  clearInterval(clock);
  detach();

  if (objUrl) URL.revokeObjectURL(objUrl);
  clearThumbs();
});
