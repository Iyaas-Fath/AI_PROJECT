(function () {
  "use strict";

  var SID_KEY = "ews-session-id";
  var sessionId = sessionStorage.getItem(SID_KEY);
  if (!sessionId) {
    sessionId = "s-" + Math.random().toString(36).slice(2, 10) + "-" + Date.now().toString(36);
    sessionStorage.setItem(SID_KEY, sessionId);
  }

  function $(id) {
    return document.getElementById(id);
  }

  function fmtId(num, digits) {
    return Number(num).toFixed(digits).replace(".", ",");
  }

  function api(path, opts) {
    opts = opts || {};
    var headers = { "X-Session": sessionId };
    if (opts.body) headers["Content-Type"] = "application/json";
    return fetch(path, {
      method: opts.method || "GET",
      headers: headers,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    }).then(function (res) {
      return res.json().catch(function () {
        return { ok: false, error: { message: "Respons server tidak valid." } };
      }).then(function (payload) {
        if (!res.ok || !payload.ok) {
          var msg = (payload && payload.error && payload.error.message) || ("Kesalahan HTTP " + res.status);
          var err = new Error(msg);
          err.status = res.status;
          throw err;
        }
        return payload.data;
      });
    });
  }

  // Web Audio EAS dual-tone siren (capped below 4s per burst so audio never loops endlessly).
  var Siren = (function () {
    var ctx = null;
    var activeNodes = [];
    var stopTimer = null;
    var enabled = true;

    function ensureCtx() {
      var AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return null;
      if (!ctx) ctx = new AudioCtx();
      if (ctx.state === "suspended") ctx.resume().catch(function () {});
      return ctx;
    }

    function stop() {
      if (stopTimer) {
        clearTimeout(stopTimer);
        stopTimer = null;
      }
      activeNodes.forEach(function (n) {
        try { n.stop(); } catch (e) {}
        try { n.disconnect(); } catch (e) {}
      });
      activeNodes = [];
    }

    function play(level) {
      stop();
      if (!enabled) return;
      var c = ensureCtx();
      if (!c) return;

      var now = c.currentTime;
      var duration = level === "TSUNAMI" ? 3.6 : 2.4;
      var master = c.createGain();
      master.gain.setValueAtTime(0.0001, now);
      master.connect(c.destination);

      var freqs = level === "TSUNAMI" ? [853, 960] : [780, 920];
      var bursts = level === "TSUNAMI" ? 3 : 2;
      var burstLen = duration / bursts;
      for (var b = 0; b < bursts; b++) {
        var t0 = now + b * burstLen;
        var t1 = t0 + burstLen * 0.72;
        master.gain.setValueAtTime(0.0001, t0);
        master.gain.exponentialRampToValueAtTime(0.11, t0 + 0.04);
        master.gain.setValueAtTime(0.11, t1 - 0.05);
        master.gain.exponentialRampToValueAtTime(0.0001, t1);
      }

      freqs.forEach(function (f) {
        var osc = c.createOscillator();
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(f, now);
        osc.connect(master);
        osc.start(now);
        osc.stop(now + duration + 0.05);
        activeNodes.push(osc);
      });

      stopTimer = setTimeout(stop, Math.ceil((duration + 0.1) * 1000));
    }

    function setEnabled(val) {
      enabled = Boolean(val);
      if (!enabled) stop();
    }

    function isEnabled() {
      return enabled;
    }

    return { play: play, stop: stop, setEnabled: setEnabled, isEnabled: isEnabled };
  })();

  var state = {
    scenarios: [],
    selectedId: null,
    cursor: 0,
    steps: [],
    cMin: 0.85,
    playTimer: null,
    busy: false,
    ragBusy: false,
    manualTime: 0,
    lastEntry: null,
    lastRoundTripMs: null,
    lastEasLevel: "MONITORING",
    lastFocusBeforeEas: null,
    introMags: [6.9, 7.2, 7.4, 7.4, 7.4],
  };

  var themeBtn = $("theme-toggle");
  function syncThemeUi() {
    var current = document.documentElement.dataset.theme === "light" ? "light" : "dark";
    themeBtn.textContent = current === "dark" ? "Mode Terang" : "Mode Gelap";
    themeBtn.setAttribute("aria-pressed", current === "light" ? "true" : "false");
    redrawCharts();
  }
  themeBtn.addEventListener("click", function () {
    var next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("ews-theme", next); } catch (e) {}
    syncThemeUi();
  });

  var studioTabs = Array.prototype.slice.call(document.querySelectorAll(".studio-tab"));
  var studioPanels = studioTabs.map(function (t) { return $(t.getAttribute("aria-controls")); });

  function selectStudioTab(idx, shouldFocus) {
    studioTabs.forEach(function (tab, i) {
      var active = i === idx;
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.tabIndex = active ? 0 : -1;
      if (studioPanels[i]) studioPanels[i].hidden = !active;
      if (active && shouldFocus) tab.focus();
    });
    if (idx === 0) {
      requestAnimationFrame(redrawCharts);
    }
  }

  studioTabs.forEach(function (tab, idx) {
    tab.addEventListener("click", function () { selectStudioTab(idx, false); });
    tab.addEventListener("keydown", function (e) {
      var next = null;
      if (e.key === "ArrowRight") next = (idx + 1) % studioTabs.length;
      else if (e.key === "ArrowLeft") next = (idx - 1 + studioTabs.length) % studioTabs.length;
      else if (e.key === "Home") next = 0;
      else if (e.key === "End") next = studioTabs.length - 1;
      if (next !== null) {
        e.preventDefault();
        selectStudioTab(next, true);
      }
    });
  });

  document.querySelectorAll("[data-jump-tab]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var targetId = btn.getAttribute("data-jump-tab");
      var idx = studioTabs.findIndex(function (t) { return t.id === targetId; });
      if (idx >= 0) {
        selectStudioTab(idx, true);
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    });
  });

  var sourcePresets = {
    tektonik: { depth: 15, noise: 5, pot: 5, buoy: 0 },
    truk: { depth: 2, noise: 90, pot: 0, buoy: 0 },
    tambang: { depth: 1, noise: 80, pot: 0, buoy: 0 },
  };
  $("m-source").addEventListener("change", function (e) {
    var p = sourcePresets[e.target.value];
    if (!p) return;
    $("m-depth").value = String(p.depth);
    $("m-noise").value = String(p.noise);
    $("m-pot").value = String(p.pot);
    $("m-buoy").value = String(p.buoy);
  });

  function renderHistorySlots(values) {
    var list = $("history");
    list.innerHTML = "";
    var arr = values || [];
    $("history-label").textContent = "Riwayat Memori Agen (" + arr.length + " dari 6)";
    for (var i = 0; i < 6; i++) {
      var li = document.createElement("li");
      if (i < arr.length) {
        var val = Number(arr[i]);
        li.textContent = fmtId(val, 1);
        li.dataset.filled = "true";
        if (val >= 4.0) li.dataset.candidate = "true";
        if (i === arr.length - 1) li.dataset.latest = "true";
      } else {
        li.textContent = "–";
      }
      list.appendChild(li);
    }
  }

  function currentScenario() {
    for (var i = 0; i < state.scenarios.length; i++) {
      if (state.scenarios[i].id === state.selectedId) return state.scenarios[i];
    }
    return null;
  }

  function renderScenarioList() {
    var box = $("scenario-list");
    box.innerHTML = "";
    if (!state.scenarios.length) {
      var note = document.createElement("p");
      note.className = "muted-text";
      note.textContent = "Tidak ada skenario tersedia.";
      box.appendChild(note);
      return;
    }

    state.scenarios.forEach(function (scn) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "scn-chip";
      btn.setAttribute("role", "radio");
      btn.setAttribute("aria-checked", scn.id === state.selectedId ? "true" : "false");
      btn.dataset.scenario = scn.id;

      var title = document.createElement("span");
      title.textContent = scn.title;
      var count = document.createElement("span");
      count.className = "scn-count";
      count.textContent = scn.steps.length + " bacaan";
      btn.appendChild(title);
      btn.appendChild(count);

      btn.addEventListener("click", function () {
        selectScenario(scn.id, true);
      });
      box.appendChild(btn);
    });
  }

  function updateScenarioDetail() {
    var scn = currentScenario();
    var detail = $("scenario-detail");
    document.querySelectorAll(".scn-chip").forEach(function (btn) {
      btn.setAttribute("aria-checked", btn.dataset.scenario === state.selectedId ? "true" : "false");
    });

    if (!scn) {
      detail.hidden = true;
      $("btn-next").disabled = true;
      $("btn-play").disabled = true;
      $("progress").textContent = "Pilih skenario dulu.";
      return;
    }
    detail.hidden = false;
    $("scenario-title-active").textContent = scn.title;
    $("scenario-summary").textContent = scn.summary;
    $("scenario-expect").textContent = scn.expectation;
    var caseEl = $("scenario-case");
    if (scn.case_note) {
      caseEl.hidden = false;
      caseEl.textContent = "Studi kasus: " + scn.case_note;
    } else {
      caseEl.hidden = true;
      caseEl.textContent = "";
    }
    syncRunButtons();
  }

  function syncRunButtons() {
    var scn = currentScenario();
    if (!scn) return;
    var total = scn.steps.length;
    var done = state.cursor >= total;
    $("btn-next").disabled = state.busy || done;
    $("btn-play").disabled = state.busy || done;
    if (done) {
      $("progress").textContent = "Selesai: " + total + " dari " + total + " pembacaan terkirim.";
    } else if (state.cursor === 0) {
      $("progress").textContent = "Siap: 0 dari " + total + " pembacaan.";
    } else {
      $("progress").textContent = "Pembacaan " + state.cursor + " dari " + total + " terkirim.";
    }
  }

  function selectScenario(id, shouldReset) {
    stopAutoplay();
    state.selectedId = id;
    state.cursor = 0;
    updateScenarioDetail();
    if (shouldReset) resetSession();
  }

  function showSimError(msg) {
    var el = $("sim-error");
    if (!msg) {
      el.hidden = true;
      el.textContent = "";
      return;
    }
    el.hidden = false;
    el.textContent = msg;
  }

  function stopAutoplay() {
    if (state.playTimer) {
      clearTimeout(state.playTimer);
      state.playTimer = null;
    }
    var playBtn = $("btn-play");
    if (playBtn) {
      playBtn.setAttribute("aria-pressed", "false");
      playBtn.textContent = "Putar Otomatis";
    }
  }

  function stepScenario() {
    var scn = currentScenario();
    if (!scn || state.busy || state.cursor >= scn.steps.length) {
      stopAutoplay();
      return Promise.resolve();
    }
    var raw = scn.steps[state.cursor];
    return sendPercept(raw).then(function (ok) {
      if (ok) {
        state.cursor += 1;
        syncRunButtons();
      } else {
        stopAutoplay();
      }
      if (state.playTimer && state.cursor < scn.steps.length) {
        state.playTimer = setTimeout(stepScenario, 1200);
      } else if (state.cursor >= scn.steps.length) {
        stopAutoplay();
      }
    });
  }

  $("btn-next").addEventListener("click", function () {
    stopAutoplay();
    stepScenario();
  });

  $("btn-play").addEventListener("click", function () {
    var scn = currentScenario();
    if (!scn) return;
    if (state.playTimer) {
      stopAutoplay();
      return;
    }
    if (state.cursor >= scn.steps.length) return;
    $("btn-play").setAttribute("aria-pressed", "true");
    $("btn-play").textContent = "Jeda Putar";
    state.playTimer = setTimeout(stepScenario, 80);
  });

  $("btn-toggle-manual").addEventListener("click", function () {
    var panel = $("manual-panel");
    var open = panel.hidden;
    panel.hidden = !open;
    $("btn-toggle-manual").setAttribute("aria-expanded", open ? "true" : "false");
    if (open) $("m-mag").focus();
  });

  function handleReset() {
    stopAutoplay();
    state.cursor = 0;
    resetSession();
  }
  $("btn-reset").addEventListener("click", handleReset);
  $("btn-history-reset").addEventListener("click", handleReset);

  $("manual-panel").addEventListener("submit", function (e) {
    e.preventDefault();
    stopAutoplay();
    var errEl = $("manual-error");
    errEl.hidden = true;
    errEl.textContent = "";

    var mag = Number($("m-mag").value);
    var depth = Number($("m-depth").value);
    var potPct = Number($("m-pot").value);
    var buoy = Number($("m-buoy").value);
    var noisePct = Number($("m-noise").value);
    var source = $("m-source").value;

    if ([mag, depth, potPct, buoy, noisePct].some(function (v) { return Number.isNaN(v); })) {
      errEl.hidden = false;
      errEl.textContent = "Semua kolom sensor wajib diisi angka.";
      return;
    }
    if (mag < 0 || mag > 10) {
      errEl.hidden = false;
      errEl.textContent = "Magnitudo harus di antara 0 dan 10 SR.";
      return;
    }
    if (depth < 0 || depth > 700) {
      errEl.hidden = false;
      errEl.textContent = "Kedalaman harus di antara 0 dan 700 km.";
      return;
    }
    if (potPct < 0 || potPct > 100 || noisePct < 0 || noisePct > 100) {
      errEl.hidden = false;
      errEl.textContent = "Persentase potensi tsunami dan noise harus 0 sampai 100%.";
      return;
    }
    if (buoy < 0 || buoy > 500) {
      errEl.hidden = false;
      errEl.textContent = "Anomali InaBuoy harus di antara 0 dan 500 cm.";
      return;
    }

    var payload = {
      t: state.manualTime,
      magnitude: mag,
      depth_km: depth,
      tsunami_potential: Number((potPct / 100).toFixed(3)),
      buoy_cm: buoy,
      noise: Number((noisePct / 100).toFixed(3)),
      source: source,
    };

    sendPercept(payload).then(function (ok) {
      if (ok) {
        state.manualTime += 3;
        $("manual-time").textContent =
          "Agen tidak membaca kolom Sumber Sebenarnya; dipakai untuk mencatat alarm palsu. Pembacaan berikutnya: detik ke-" + state.manualTime + ".";
      }
    });
  });

  function sendPercept(raw) {
    state.busy = true;
    syncRunButtons();
    $("btn-manual").disabled = true;
    showSimError("");
    var t0 = performance.now();

    return api("/api/step", { method: "POST", body: raw }).then(function (entry) {
      var roundTripMs = Math.max(1, Math.round(performance.now() - t0));
      state.steps.push(entry);
      state.lastEntry = entry;
      state.lastRoundTripMs = roundTripMs;
      state.manualTime = Math.max(state.manualTime, Math.round(entry.percept.t) + 3);
      $("manual-time").textContent =
        "Agen tidak membaca kolom Sumber Sebenarnya; dipakai untuk mencatat alarm palsu. Pembacaan berikutnya: detik ke-" + state.manualTime + ".";
      renderStep(entry, roundTripMs);
      return true;
    }).catch(function (err) {
      showSimError("Gagal memproses pembacaan: " + err.message);
      return false;
    }).finally(function () {
      state.busy = false;
      $("btn-manual").disabled = false;
      syncRunButtons();
    });
  }

  function resetSession() {
    Siren.stop();
    closeEas();
    state.busy = true;
    return api("/api/reset", { method: "POST", body: {} }).then(function (snap) {
      state.steps = [];
      state.cMin = snap.c_min;
      state.manualTime = 0;
      state.lastEntry = null;
      state.lastRoundTripMs = null;
      state.lastEasLevel = "MONITORING";
      $("manual-time").textContent =
        "Agen tidak membaca kolom Sumber Sebenarnya; dipakai untuk mencatat alarm palsu. Pembacaan berikutnya: detik ke-0.";
      showSimError("");
      renderEmptyState();
    }).catch(function (err) {
      showSimError("Gagal mengatur ulang sesi: " + err.message);
    }).finally(function () {
      state.busy = false;
      syncRunButtons();
    });
  }

  var cMinInput = $("c-min");
  var cMinTimer = null;
  function updateCMinMarker(pct) {
    $("c-min-out").textContent = pct + "%";
    $("cmin-label").textContent = "C_MIN: " + pct + "%";
    $("conf-cmin").style.left = pct + "%";
    $("synth-cmin").textContent = "AMBANG SIMULASI: C_MIN " + pct + "%";
  }
  cMinInput.addEventListener("input", function () {
    var pct = Number(cMinInput.value);
    state.cMin = pct / 100;
    updateCMinMarker(pct);
    redrawCharts();
    if (cMinTimer) clearTimeout(cMinTimer);
    cMinTimer = setTimeout(function () {
      api("/api/config", { method: "POST", body: { c_min: pct / 100 } }).catch(function (err) {
        showSimError("Gagal menyimpan C_MIN: " + err.message);
      });
    }, 140);
  });

  function syncSirenButtons() {
    var on = Siren.isEnabled();
    var btn = $("btn-siren-toggle");
    btn.setAttribute("aria-pressed", on ? "true" : "false");
    btn.textContent = on ? "Sirene: Aktif" : "Sirene: Dibisukan";

    var muteBtn = $("eas-mute");
    muteBtn.setAttribute("aria-pressed", on ? "false" : "true");
    muteBtn.textContent = on ? "Matikan Sirene" : "Nyalakan Sirene";
    $("eas-siren-label").textContent = on ? "AKTIF" : "DIBISUKAN";

    if (state.lastEntry && state.lastEntry.mbra.public_warning) {
      $("tv-siren-state").textContent = on ? "SIRENE: BERBUNYI" : "SIRENE: DIBISUKAN";
    }
  }

  $("btn-siren-toggle").addEventListener("click", function () {
    Siren.setEnabled(!Siren.isEnabled());
    syncSirenButtons();
  });

  function renderStep(entry, roundTripMs) {
    var p = entry.percept;
    var noisePct = Math.round(p.noise * 100);
    $("readout-meta").textContent =
      "BACAAN #" + entry.index + " · T+" + p.t + " DTK · SUMBER: " + p.source_label.toUpperCase();
    $("val-mag").textContent = fmtId(p.magnitude, 1) + " SR";
    $("val-depth").textContent = "Kedalaman " + p.depth_km + " km";
    $("val-pot").textContent = Math.round(p.tsunami_potential * 100) + "%";
    $("val-buoy").textContent = (p.buoy_cm > 0 ? "+" : "") + p.buoy_cm + " cm";
    $("val-noise").textContent = noisePct + "%";
    $("val-source").textContent = p.source_label;
    $("noise-cell").dataset.warn = noisePct >= 50 ? "true" : "false";

    var latencyEl = $("latency");
    latencyEl.innerHTML = "";
    latencyEl.appendChild(document.createTextNode("Respons keputusan: "));
    var strong = document.createElement("strong");
    strong.textContent = roundTripMs + " ms (" + fmtId(roundTripMs / 1000, 2) + " dtk)";
    latencyEl.appendChild(strong);
    latencyEl.appendChild(document.createTextNode(
      " · Komputasi server " + entry.server_ms + " ms (target standar < 30 detik)."
    ));

    renderAgentCard("agent-sra", "sra-badge", entry.sra, entry.score.sra, true);
    renderAgentCard("agent-mbra", "mbra-badge", entry.mbra, entry.score.mbra, false);
    renderTvMonitor(entry.mbra);
    renderRationalDetails(entry.mbra, entry.c_min);
    highlightPseudocode(entry);
    appendLogRow(entry);
    redrawCharts();

    var globalBadge = $("global-status-badge");
    globalBadge.dataset.level = entry.mbra.level;
    $("global-status-text").textContent = entry.mbra.level;

    // Only auto-open full-screen EAS on initial activation or escalation (EARTHQUAKE -> TSUNAMI) so repeated steps do not trap focus.
    if (entry.mbra.public_warning) {
      var escalated = state.lastEasLevel === "MONITORING" ||
        (state.lastEasLevel === "EARTHQUAKE" && entry.mbra.level === "TSUNAMI");
      if (escalated) {
        Siren.play(entry.mbra.level);
        if ($("pref-breakin").checked) {
          openEas(entry.mbra.level, entry);
        }
      }
    }
    state.lastEasLevel = entry.mbra.level;
  }

  function renderAgentCard(cardId, badgeId, decision, score, isReflex) {
    var card = $(cardId);
    var badge = $(badgeId);
    if (isReflex && decision.public_warning) {
      badge.dataset.level = "BREAKIN";
      badge.textContent = "BREAK-IN";
    } else {
      badge.dataset.level = decision.level;
      badge.textContent = decision.level;
    }

    var reasons = card.querySelector(".reasons");
    reasons.innerHTML = "";
    decision.reasons.forEach(function (r) {
      var li = document.createElement("li");
      li.textContent = r;
      reasons.appendChild(li);
    });

    var falseEl = card.querySelector('[data-score="false"]');
    falseEl.textContent = String(score.false_alarms);
    falseEl.dataset.bad = score.false_alarms > 0 ? "true" : "false";
    card.querySelector('[data-score="breaks"]').textContent = String(score.break_in_steps);
    card.querySelector('[data-score="delay"]').textContent =
      decision.delay_s == null ? "–" : decision.delay_s + " dtk";
  }

  function renderTvMonitor(mbra) {
    var frame = $("tv-frame");
    var tv = mbra.tv;
    frame.dataset.break = tv.break_in ? "true" : "false";
    frame.dataset.level = mbra.level;
    $("tv-mode-label").textContent = tv.break_in ? "BREAK-IN AKTIF" : "SIARAN NORMAL";
    $("tv-kicker").textContent = tv.break_in ? tv.kicker : "STATUS: PEMANTAUAN RUTIN";
    $("tv-headline").textContent = tv.headline;
    $("tv-detail").textContent = tv.detail || (mbra.reasons[mbra.reasons.length - 1] || "Siaran berjalan normal.");

    var actList = $("tv-actions");
    actList.innerHTML = "";
    (tv.actions || []).slice(0, 3).forEach(function (act) {
      var li = document.createElement("li");
      li.textContent = "• " + act;
      actList.appendChild(li);
    });

    $("tv-siren-state").textContent = tv.siren
      ? (Siren.isEnabled() ? "SIRENE: BERBUNYI" : "SIRENE: DIBISUKAN")
      : "SIRENE: NONAKTIF";
  }

  function renderRationalDetails(mbra, cMin) {
    var meter = $("conf-meter");
    var fill = $("conf-fill");
    var out = $("conf-out");

    if (mbra.confidence == null) {
      out.textContent = "–";
      fill.style.width = "0%";
      meter.dataset.pass = "false";
      meter.setAttribute("aria-valuenow", "0");
      meter.setAttribute("aria-valuetext", "Tidak dihitung (bukan kandidat gempa)");
    } else {
      var pct = Math.round(mbra.confidence * 100);
      var pass = mbra.confidence >= cMin;
      out.textContent = pct + "%";
      fill.style.width = pct + "%";
      meter.dataset.pass = pass ? "true" : "false";
      meter.setAttribute("aria-valuenow", String(pct));
      meter.setAttribute("aria-valuetext", pct + " persen");
    }

    if (mbra.state) {
      var pill = $("state-mode-pill");
      pill.textContent = "STATE: " + mbra.state.mode + " · TENANG " + mbra.state.quiet_streak;
      pill.dataset.mode = mbra.state.mode;
      renderHistorySlots(mbra.state.history);
    }

    var comp = mbra.components || {};
    $("comp-signal").textContent = comp.signal == null ? "–" : Math.round(comp.signal * 100) + "%";
    $("comp-persistence").textContent = comp.persistence == null ? "–" : Math.round(comp.persistence * 100) + "%";
    $("comp-noise_factor").textContent = comp.noise_factor == null ? "–" : fmtId(comp.noise_factor, 2) + "×";
    $("comp-tsunami_score").textContent = comp.tsunami_score == null ? "–" : fmtId(comp.tsunami_score, 2);
  }

  function highlightPseudocode(entry) {
    document.querySelectorAll("#pseudo span[data-l]").forEach(function (sp) {
      sp.removeAttribute("data-on");
    });

    function mark(keys, kind) {
      keys.forEach(function (k) {
        var el = document.querySelector('#pseudo span[data-l="' + k + '"]');
        if (el) el.dataset.on = kind || "true";
      });
    }

    mark(["loop", "read", "update", "cand", "save", "wait"], "true");
    if (entry.percept.magnitude >= 4.0) {
      mark(["est", "evstate", "conf"], "true");
      if (entry.mbra.confidence != null && entry.mbra.confidence >= entry.c_min) {
        var ts = entry.mbra.components && entry.mbra.components.tsunami_score;
        if (ts != null && ts >= 0.6) {
          mark(["tsu"], "true");
          mark(["tsu-a"], "hit");
        } else {
          mark(["tsu", "eq"], "true");
          mark(["eq-a"], "hit");
        }
        if (entry.mbra.public_warning) mark(["pub", "eas", "active"], "hit");
      } else {
        mark(["mon"], "true");
        mark(["mon-a"], "hit");
      }
    }
  }

  function appendLogRow(entry) {
    var tbody = $("log-body");
    var empty = tbody.querySelector(".log-empty");
    if (empty) empty.remove();

    var p = entry.percept;
    var nonTectonic = p.source === "truk" || p.source === "tambang";
    var tr = document.createElement("tr");

    function td(text, cls) {
      var cell = document.createElement("td");
      if (cls) cell.className = cls;
      cell.textContent = text;
      return cell;
    }

    function levelTd(dec) {
      var cell = document.createElement("td");
      var badge = document.createElement("span");
      badge.className = "status-badge";
      badge.dataset.level = dec.level;
      badge.textContent = dec.level;
      cell.appendChild(badge);
      if (dec.public_warning && nonTectonic) {
        var flag = document.createElement("span");
        flag.className = "false-flag";
        flag.textContent = "(alarm palsu)";
        cell.appendChild(flag);
      }
      return cell;
    }

    tr.appendChild(td("#" + entry.index, "num-cell"));
    tr.appendChild(td("T+" + p.t + "s", "num-cell"));
    tr.appendChild(td(fmtId(p.magnitude, 1) + " SR", "num-cell"));
    tr.appendChild(td(Math.round(p.noise * 100) + "%", "num-cell"));
    tr.appendChild(td(Math.round(p.tsunami_potential * 100) + "%", "num-cell"));
    tr.appendChild(td(p.buoy_cm + " cm", "num-cell"));
    tr.appendChild(td(p.source_label));
    tr.appendChild(levelTd(entry.sra));
    tr.appendChild(levelTd(entry.mbra));
    tr.appendChild(td(entry.mbra.confidence == null ? "–" : Math.round(entry.mbra.confidence * 100) + "%", "num-cell"));

    tbody.appendChild(tr);
    $("log-count").textContent = state.steps.length + " pembacaan di sesi ini";
  }

  function renderEmptyState() {
    $("readout-meta").textContent = "BELUM ADA PEMBACAAN";
    $("val-mag").textContent = "–";
    $("val-depth").textContent = "Kedalaman –";
    $("val-pot").textContent = "–";
    $("val-buoy").textContent = "–";
    $("val-noise").textContent = "–";
    $("val-source").textContent = "Truk / tambang";
    $("noise-cell").dataset.warn = "false";
    $("latency").textContent = "Waktu respons komputasi akan diukur saat pembacaan pertama dikirim (target standar < 30 detik).";

    $("global-status-badge").dataset.level = "MONITORING";
    $("global-status-text").textContent = "MONITORING";

    [
      { card: "agent-sra", badge: "sra-badge" },
      { card: "agent-mbra", badge: "mbra-badge" },
    ].forEach(function (item) {
      var card = $(item.card);
      var badge = $(item.badge);
      badge.dataset.level = "MONITORING";
      badge.textContent = "BELUM ADA DATA";
      card.querySelector(".reasons").innerHTML = '<li class="muted-text">Menunggu pembacaan sensor pertama.</li>';
      var f = card.querySelector('[data-score="false"]');
      f.textContent = "0";
      f.dataset.bad = "false";
      card.querySelector('[data-score="breaks"]').textContent = "0";
      card.querySelector('[data-score="delay"]').textContent = "–";
    });

    var frame = $("tv-frame");
    frame.dataset.break = "false";
    frame.dataset.level = "MONITORING";
    $("tv-mode-label").textContent = "SIARAN NORMAL";
    $("tv-kicker").textContent = "STATUS: PEMANTAUAN RUTIN";
    $("tv-headline").textContent = "Tidak ada peringatan publik aktif";
    $("tv-detail").textContent = "Siaran berjalan normal. Kirim pembacaan sensor untuk melihat respons TV Digital EAS.";
    $("tv-actions").innerHTML = "";
    $("tv-siren-state").textContent = "SIRENE: NONAKTIF";

    renderRationalDetails({
      confidence: null,
      components: {},
      state: { mode: "NORMAL", quiet_streak: 0, history: [] },
    }, state.cMin);

    document.querySelectorAll("#pseudo span[data-l]").forEach(function (sp) {
      sp.removeAttribute("data-on");
    });
    var initLine = document.querySelector('#pseudo span[data-l="init"]');
    if (initLine) initLine.dataset.on = "true";

    $("log-body").innerHTML =
      '<tr class="log-empty"><td colspan="10">Belum ada pembacaan. Buka tab Simulator lalu kirim pembacaan sensor untuk merekam log perbandingan kedua agen.</td></tr>';
    $("log-count").textContent = "0 pembacaan di sesi ini";
    redrawCharts();
  }

  var easDialog = $("eas");
  var easCloseBtn = $("eas-close");

  function fillEasContent(level, entry) {
    var isTsunami = level === "TSUNAMI";
    $("eas-mode-eq").setAttribute("aria-pressed", isTsunami ? "false" : "true");
    $("eas-mode-tsu").setAttribute("aria-pressed", isTsunami ? "true" : "false");

    var confTxt = "";
    if (entry && entry.mbra && entry.mbra.confidence != null) {
      confTxt = " · CONFIDENCE " + Math.round(entry.mbra.confidence * 100) + "%";
    }

    if (isTsunami) {
      $("eas-kicker").textContent = "PERINGATAN DINI TSUNAMI" + confTxt;
      $("eas-headline").textContent = "SEGERA JAUHI PANTAI, EVAKUASI KE TEMPAT TINGGI!";
      $("eas-detail").textContent = (entry && entry.mbra && entry.mbra.tv && entry.mbra.tv.detail) ||
        "InaTEWS dan pelampung InaBuoy mendeteksi potensi tsunami tinggi. Segera menjauh dari garis pantai menuju dataran tinggi.";
      setEasActions(["Lari ke tempat lebih tinggi", "Jangan kembali ke area pantai", "Ikuti jalur evakuasi resmi BMKG"]);
    } else {
      $("eas-kicker").textContent = "PERINGATAN DINI GEMPA BUMI" + confTxt;
      $("eas-headline").textContent = "MERUNDUK, LINDUNGI KEPALA, MENJAUH DARI KACA!";
      $("eas-detail").textContent = (entry && entry.mbra && entry.mbra.tv && entry.mbra.tv.detail) ||
        "Agen rasional mendeteksi gempa tektonik kuat dengan keyakinan mencapai ambang C_MIN. Berlindung di bawah meja kokoh.";
      setEasActions(["Berlindung di bawah meja kokoh", "Jauhi kaca dan rak tinggi", "Keluar setelah guncangan berhenti"]);
    }

    if (entry && entry.percept) {
      $("eas-mag").textContent = fmtId(entry.percept.magnitude, 1) + " SR";
      $("eas-depth").textContent = entry.percept.depth_km + " km";
      $("eas-latency").textContent = state.lastRoundTripMs != null ? state.lastRoundTripMs + " ms" : entry.server_ms + " ms";
    } else {
      $("eas-mag").textContent = isTsunami ? "7,4 SR (uji)" : "5,4 SR (uji)";
      $("eas-depth").textContent = isTsunami ? "10 km (uji)" : "15 km (uji)";
      $("eas-latency").textContent = "Pratinjau";
    }
    syncSirenButtons();
  }

  function setEasActions(items) {
    var list = $("eas-actions");
    list.innerHTML = "";
    items.forEach(function (text) {
      var li = document.createElement("li");
      li.textContent = text;
      list.appendChild(li);
    });
  }

  function openEas(level, entry) {
    fillEasContent(level, entry);
    if (!easDialog.open) {
      state.lastFocusBeforeEas = document.activeElement;
      if (typeof easDialog.showModal === "function") easDialog.showModal();
      else easDialog.setAttribute("open", "");
      easCloseBtn.focus();
    }
  }

  function closeEas() {
    Siren.stop();
    if (easDialog.open) {
      if (typeof easDialog.close === "function") easDialog.close();
      else easDialog.removeAttribute("open");
    }
    if (state.lastFocusBeforeEas && typeof state.lastFocusBeforeEas.focus === "function") {
      state.lastFocusBeforeEas.focus();
      state.lastFocusBeforeEas = null;
    }
  }

  $("btn-open-eas").addEventListener("click", function () {
    var level = (state.lastEntry && state.lastEntry.mbra.level === "TSUNAMI") ? "TSUNAMI" : "EARTHQUAKE";
    Siren.play(level);
    openEas(level, state.lastEntry);
  });
  $("eas-mode-eq").addEventListener("click", function () {
    fillEasContent("EARTHQUAKE", state.lastEntry);
  });
  $("eas-mode-tsu").addEventListener("click", function () {
    fillEasContent("TSUNAMI", state.lastEntry);
  });
  $("eas-mute").addEventListener("click", function () {
    Siren.setEnabled(!Siren.isEnabled());
    syncSirenButtons();
  });
  easCloseBtn.addEventListener("click", closeEas);
  easDialog.addEventListener("close", function () {
    Siren.stop();
  });

  // Multi-Agent RAG panel (Salve et al., arXiv:2412.05838v1)
  function runRagQuery(question) {
    var q = (question || "").trim();
    var errEl = $("rag-error");
    errEl.hidden = true;
    errEl.textContent = "";
    if (!q) {
      errEl.hidden = false;
      errEl.textContent = "Tulis pertanyaan dulu sebelum menjalankan Multi-Agen RAG.";
      $("rag-input").focus();
      return;
    }
    if (state.ragBusy) return;
    state.ragBusy = true;
    $("btn-run-rag").disabled = true;
    $("synth-mode").textContent = "Mengeksekusi 3 agen spesialis dan menyintesis jawaban...";
    $("synth-badge").dataset.level = "MONITORING";
    $("synth-badge").textContent = "MEMPROSES";

    api("/api/rag", { method: "POST", body: { question: q } }).then(function (data) {
      data.agents.forEach(function (ag) {
        var sEl = $("s-" + ag.id);
        var qEl = $("q-" + ag.id);
        var rEl = $("r-" + ag.id);
        if (sEl && ag.schema) sEl.textContent = "Schema: " + ag.schema;
        if (qEl) qEl.textContent = ag.query;
        if (rEl) rEl.textContent = ag.result;
      });
      if (data.pipeline && data.pipeline.length) {
        var items = document.querySelectorAll("#rag-pipeline .pipe-step");
        data.pipeline.forEach(function (step, idx) {
          var detailEl = $("pipe-" + idx);
          if (detailEl) detailEl.textContent = step.detail;
          if (items[idx]) items[idx].dataset.done = "true";
        });
      }
      $("rag-metric-latency").textContent = data.metrics.latency_ms + " ms";
      $("rag-metric-records").textContent = data.metrics.records_retrieved + " rekaman";
      $("rag-metric-context").textContent = data.metrics.context_chars + " / " + data.metrics.corpus_chars + " kar";

      $("synth-mode").textContent = "Mode sintesis: " + data.synthesis.mode;
      $("synth-badge").dataset.level = data.synthesis.decision_level;
      $("synth-badge").textContent = data.synthesis.decision_badge;
      $("synth-answer").textContent = data.synthesis.answer;
      $("synth-cmin").textContent = "AMBANG SIMULASI: C_MIN " + data.synthesis.c_min_pct + "%";
    }).catch(function (err) {
      errEl.hidden = false;
      errEl.textContent = "Gagal menjalankan Multi-Agen RAG: " + err.message;
      $("synth-mode").textContent = "Eksekusi gagal. Coba ulangi.";
    }).finally(function () {
      state.ragBusy = false;
      $("btn-run-rag").disabled = false;
    });
  }

  $("rag-form").addEventListener("submit", function (e) {
    e.preventDefault();
    runRagQuery($("rag-input").value);
  });

  document.querySelectorAll(".rag-preset").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll(".rag-preset").forEach(function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      var q = btn.getAttribute("data-q") || "";
      $("rag-input").value = q;
      runRagQuery(q);
    });
  });

  function redrawCharts() {
    if (!window.EWSChart) return;
    var introCanvas = $("intro-canvas");
    if (introCanvas && window.EWSChart.drawIntro) {
      window.EWSChart.drawIntro(introCanvas, state.introMags);
    }
    var simCanvas = $("chart");
    if (simCanvas) {
      $("chart-empty").hidden = state.steps.length > 0;
      window.EWSChart.drawSim(simCanvas, state.steps, state.cMin);
    }
  }

  var resizeTimer = null;
  window.addEventListener("resize", function () {
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(redrawCharts, 120);
  });

  renderHistorySlots([]);
  syncSirenButtons();
  syncThemeUi();

  Promise.all([api("/api/meta"), api("/api/state")]).then(function (res) {
    var meta = res[0];
    var snap = res[1];
    state.scenarios = meta.scenarios || [];
    var palu = state.scenarios.filter(function (s) { return s.id === "palu"; })[0];
    if (palu) {
      state.introMags = palu.steps.map(function (st) { return st.magnitude; });
    }
    state.cMin = snap.c_min || 0.85;
    var pct = Math.round(state.cMin * 100);
    cMinInput.value = String(pct);
    updateCMinMarker(pct);

    if (state.scenarios.length) {
      state.selectedId = state.scenarios[1] ? state.scenarios[1].id : state.scenarios[0].id;
    }
    renderScenarioList();
    updateScenarioDetail();

    if (snap.steps && snap.steps.length) {
      state.steps = snap.steps;
      snap.steps.forEach(function (entry, idx) {
        if (idx < snap.steps.length - 1) appendLogRow(entry);
      });
      var last = snap.steps[snap.steps.length - 1];
      state.lastEntry = last;
      renderStep(last, Math.max(1, Math.round(last.server_ms)));
    } else {
      renderEmptyState();
    }

    window.dispatchEvent(new CustomEvent("ews:meta", { detail: meta }));
  }).catch(function (err) {
    $("progress").textContent = "Gagal memuat skenario.";
    showSimError("Server simulator belum merespons: " + err.message);
  });

  window.EWS = {
    api: api,
    getSessionId: function () { return sessionId; },
  };
})();
