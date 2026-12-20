(() => {
  const allowedTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
  const themeStorageKey = "harvestify-theme";
  const historyStorageKey = "harvestify-prediction-history";
  const legacyHistoryStorageKeys = [
    "harvestify-history",
    "harvestifyPredictionHistory",
    "prediction-history",
    "predictionHistory",
  ];
  const pendingImageKey = "harvestify-pending-image";
  const historyLimit = 12;

  const cameraState = {
    stream: null,
    facingMode: "environment",
  };

  function qs(selector, root = document) {
    return root.querySelector(selector);
  }

  function qsa(selector, root = document) {
    return Array.from(root.querySelectorAll(selector));
  }

  function storageGet(key) {
    try {
      return localStorage.getItem(key);
    } catch (error) {
      return null;
    }
  }

  function storageSet(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch (error) {
      // Storage can be blocked in private browsing; the app should still work.
    }
  }

  function storageRemove(key) {
    try {
      localStorage.removeItem(key);
    } catch (error) {
      // Ignore storage failures so prediction forms keep working.
    }
  }

  function sessionGet(key) {
    try {
      return sessionStorage.getItem(key);
    } catch (error) {
      return null;
    }
  }

  function sessionSet(key, value) {
    try {
      sessionStorage.setItem(key, value);
    } catch (error) {
      // Large images can exceed storage quota. History will simply omit thumbnail.
    }
  }

  function sessionRemove(key) {
    try {
      sessionStorage.removeItem(key);
    } catch (error) {
      // Ignore session storage failures.
    }
  }

  function preferredTheme() {
    const stored = storageGet(themeStorageKey);
    if (stored === "light" || stored === "dark") return stored;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function applyTheme(theme, persist = true) {
    const nextTheme = theme === "dark" ? "dark" : "light";
    document.documentElement.dataset.theme = nextTheme;
    if (persist) storageSet(themeStorageKey, nextTheme);

    const toggle = qs("[data-theme-toggle]");
    if (toggle) {
      const isDark = nextTheme === "dark";
      toggle.setAttribute("aria-pressed", String(isDark));
      toggle.setAttribute("aria-label", isDark ? "Switch to light theme" : "Switch to dark theme");
    }
  }

  function initializeTheme() {
    applyTheme(preferredTheme(), false);
    const toggle = qs("[data-theme-toggle]");
    if (toggle) {
      toggle.addEventListener("click", () => {
        const current = document.documentElement.dataset.theme === "dark" ? "dark" : "light";
        applyTheme(current === "dark" ? "light" : "dark");
      });
    }

    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const syncSystemTheme = (event) => {
      if (!storageGet(themeStorageKey)) {
        applyTheme(event.matches ? "dark" : "light", false);
      }
    };
    if (media.addEventListener) {
      media.addEventListener("change", syncSystemTheme);
    } else if (media.addListener) {
      media.addListener(syncSystemTheme);
    }

    window.HarvestifyTheme = {
      getTheme: () => document.documentElement.dataset.theme,
      setTheme: (theme) => applyTheme(theme),
    };
  }

  function setMessage(message) {
    const box = qs("#image-message");
    if (!box) return;
    box.textContent = message;
    box.classList.toggle("d-none", !message);
  }

  function setSuccess(message) {
    const box = qs("#image-success");
    if (!box) return;
    box.textContent = message;
    box.classList.toggle("d-none", !message);
  }

  function clearNotifications() {
    setMessage("");
    setSuccess("");
  }

  function setPreviewStatus(message, tone = "info") {
    const status = qs("[data-preview-status]");
    if (!status) return;
    status.textContent = message;
    status.dataset.tone = tone;
  }

  function setCameraStatus(message) {
    const status = qs("[data-camera-status]");
    if (status) status.textContent = message;
  }

  function setSubmitEnabled(enabled) {
    const button = qs("[data-submit-prediction]");
    if (!button) return;
    button.disabled = !enabled;
    const clearButton = qs("[data-clear-image]");
    if (clearButton) clearButton.disabled = !enabled;
  }

  function maxUploadBytes() {
    const form = qs("[data-disease-form]");
    const configured = Number(form && form.dataset.maxUploadBytes);
    return Number.isFinite(configured) && configured > 0 ? configured : 5 * 1024 * 1024;
  }

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes)) return "-";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function updateFileDetails(file) {
    const strip = qs("[data-file-details]");
    const name = qs("[data-file-name]");
    const size = qs("[data-file-size]");
    if (!strip || !name || !size) return;
    strip.classList.toggle("d-none", !file);
    name.textContent = file ? file.name : "-";
    size.textContent = file ? formatBytes(file.size) : "-";
  }

  function setPreviewMeta({ source = "-", name = "-", resolution = "-", timestamp = "-" }) {
    const fields = {
      "[data-preview-source]": source,
      "[data-preview-name]": name,
      "[data-preview-resolution]": resolution,
      "[data-preview-timestamp]": timestamp,
    };

    Object.entries(fields).forEach(([selector, value]) => {
      const node = qs(selector);
      if (node) node.textContent = value;
    });
  }

  function clearPreview() {
    const preview = qs("#output-image");
    const panel = qs("[data-preview-panel]");
    if (preview) preview.removeAttribute("src");
    if (panel) panel.classList.add("d-none");
    setPreviewMeta({});
    setPreviewStatus("Waiting for image");
    setSubmitEnabled(false);
    updateFileDetails(null);
    const retakeButton = qs("[data-camera-retake]");
    if (retakeButton) retakeButton.disabled = true;
    const useButton = qs("[data-camera-use]");
    if (useButton) useButton.disabled = true;
  }

  function showPreview(dataUrl, meta) {
    const preview = qs("#output-image");
    const panel = qs("[data-preview-panel]");
    if (!preview || !panel) return;

    const probe = new Image();
    probe.onload = () => {
      preview.src = dataUrl;
      panel.classList.remove("d-none");
      setPreviewMeta({
        ...meta,
        resolution: `${probe.naturalWidth} x ${probe.naturalHeight}`,
      });

      if (probe.naturalWidth < 224 || probe.naturalHeight < 224) {
        setMessage("Please upload only a clear plant or leaf image.");
        setPreviewStatus("Image may be too small", "warning");
      } else {
        setSuccess("Image ready for analysis.");
        setPreviewStatus("Ready for analysis", "success");
      }

      sessionSet(pendingImageKey, dataUrl);
      setSubmitEnabled(true);
    };
    probe.onerror = () => {
      setMessage("Please upload only a clear plant or leaf image.");
      clearPreview();
    };
    probe.src = dataUrl;
  }

  function clearCapturedData() {
    const hidden = qs("#captured-image-data");
    if (hidden) hidden.value = "";
    sessionRemove(pendingImageKey);
  }

  function clearUploadInput() {
    const input = qs("[data-image-input]");
    if (input) input.value = "";
  }

  function resetDiseaseImageState() {
    clearNotifications();
    clearPreview();
    clearCapturedData();
  }

  function stopCamera() {
    if (cameraState.stream) {
      cameraState.stream.getTracks().forEach((track) => track.stop());
      cameraState.stream = null;
    }

    const video = qs("#camera-preview");
    if (video) video.srcObject = null;
    setCameraStatus("Camera is closed.");

    qsa("[data-camera-capture], [data-camera-switch], [data-camera-close]").forEach((button) => {
      button.disabled = true;
    });
    const useButton = qs("[data-camera-use]");
    if (useButton) useButton.disabled = true;
    const openButton = qs("[data-camera-open]");
    if (openButton) openButton.disabled = false;
  }

  function isSecureCameraOrigin() {
    return window.isSecureContext;
  }

  async function openCamera() {
    clearNotifications();

    if (!isSecureCameraOrigin()) {
      setMessage("Unable to access your camera. Please upload an image instead.");
      setCameraStatus("Camera is unavailable.");
      return;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setMessage("Unable to access your camera. Please upload an image instead.");
      setCameraStatus("Camera is unavailable.");
      return;
    }

    stopCamera();
    const video = qs("#camera-preview");
    if (!video) return;

    try {
      cameraState.stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: cameraState.facingMode },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      });
      video.srcObject = cameraState.stream;
      await video.play();

      qsa("[data-camera-capture], [data-camera-switch], [data-camera-close]").forEach((button) => {
        button.disabled = false;
      });
      const retakeButton = qs("[data-camera-retake]");
      if (retakeButton) retakeButton.disabled = true;
      const useButton = qs("[data-camera-use]");
      if (useButton) useButton.disabled = true;
      const openButton = qs("[data-camera-open]");
      if (openButton) openButton.disabled = true;
      setCameraStatus("Camera is live. Capture a clear close-up image of a single leaf.");
      setSuccess("Camera is ready. Point it at a clear plant leaf and capture.");
    } catch (error) {
      stopCamera();
      setMessage("Camera permission was denied or the camera is unavailable. Please upload an image instead.");
      setCameraStatus("Camera permission was denied or the camera is unavailable.");
    }
  }

  function captureCameraFrame() {
    const video = qs("#camera-preview");
    const canvas = qs("#camera-canvas");
    const hidden = qs("#captured-image-data");
    if (!video || !canvas || !hidden || !video.videoWidth || !video.videoHeight) {
      setMessage("Camera is not ready yet. Please try again.");
      return;
    }

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext("2d");
    if (!context) {
      setMessage("Camera image could not be captured. Please try again.");
      return;
    }
    context.drawImage(video, 0, 0, canvas.width, canvas.height);

    const dataUrl = canvas.toDataURL("image/jpeg", 0.92);
    hidden.value = dataUrl;
    clearUploadInput();
    stopCamera();

    const timestamp = new Date().toLocaleString();
    sessionSet(pendingImageKey, dataUrl);
    showPreview(dataUrl, {
      source: "Camera capture",
      name: `camera-capture-${Date.now()}.jpg`,
      timestamp,
    });
    const retakeButton = qs("[data-camera-retake]");
    if (retakeButton) retakeButton.disabled = false;
    const useButton = qs("[data-camera-use]");
    if (useButton) useButton.disabled = false;
  }

  async function switchCamera() {
    cameraState.facingMode = cameraState.facingMode === "environment" ? "user" : "environment";
    const select = qs("[data-camera-facing]");
    if (select) select.value = cameraState.facingMode;
    await openCamera();
  }

  function setInputMethod(method) {
    qsa("[data-method-card]").forEach((card) => {
      card.classList.toggle("active", card.dataset.methodCard === method);
    });
    qsa("[data-input-panel]").forEach((panel) => {
      panel.classList.toggle("d-none", panel.dataset.inputPanel !== method);
    });

    resetDiseaseImageState();
    if (method === "upload") {
      stopCamera();
    } else {
      clearUploadInput();
    }
  }

  function readHistory() {
    try {
      const parsed = JSON.parse(storageGet(historyStorageKey) || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch (error) {
      return [];
    }
  }

  function writeHistory(records) {
    storageSet(historyStorageKey, JSON.stringify(records.slice(0, historyLimit)));
  }

  function clearPredictionHistory() {
    storageRemove(historyStorageKey);
    legacyHistoryStorageKeys.forEach((key) => storageRemove(key));
    sessionRemove(pendingImageKey);
    const detail = qs("[data-history-detail]");
    if (detail) {
      detail.classList.add("d-none");
      detail.textContent = "";
    }
    renderPredictionHistory("History cleared.");
  }

  function recordSignature(record) {
    return [record.type, record.crop, record.title, record.message].join("|");
  }

  function savePredictionRecord() {
    const source = qs("#prediction-history-record");
    if (!source) return;

    let record;
    try {
      record = JSON.parse(source.textContent);
    } catch (error) {
      return;
    }

    const now = new Date();
    const pendingImage = record.type === "Disease" ? sessionGet(pendingImageKey) : null;
    const nextRecord = {
      ...record,
      id: window.crypto && window.crypto.randomUUID
        ? window.crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(16).slice(2)}`,
      createdAt: now.toISOString(),
      thumbnail: pendingImage || "",
    };

    const records = readHistory();
    const latest = records[0];
    if (latest && recordSignature(latest) === recordSignature(nextRecord)) {
      const latestTime = new Date(latest.createdAt).getTime();
      if (Number.isFinite(latestTime) && now.getTime() - latestTime < 10000) {
        sessionRemove(pendingImageKey);
        return;
      }
    }

    writeHistory([nextRecord, ...records]);
    sessionRemove(pendingImageKey);
  }

  function renderPredictionHistory(statusMessage = "") {
    const list = qs("[data-prediction-history-list]");
    const countNode = qs("[data-history-count]");
    const statusNode = qs("[data-history-status]");
    const clearButtons = qsa("[data-clear-history]");
    if (!list && !countNode) return;

    const records = readHistory();
    if (countNode) countNode.textContent = String(records.length);
    clearButtons.forEach((button) => {
      button.disabled = records.length === 0;
      button.classList.toggle("disabled", records.length === 0);
      button.setAttribute(
        "aria-label",
        records.length === 0 ? "Prediction history is already clear" : "Clear prediction history"
      );
    });
    if (statusNode) {
      statusNode.textContent = statusMessage
        || (records.length
          ? `${records.length} prediction${records.length === 1 ? "" : "s"} saved only in this browser.`
          : "No saved prediction history in this browser.");
    }
    if (!list) return;

    list.textContent = "";
    if (!records.length) {
      const empty = document.createElement("div");
      empty.className = "history-empty";
      const strong = document.createElement("strong");
      strong.textContent = "No predictions yet.";
      const span = document.createElement("span");
      span.textContent = "Your crop, fertilizer, and disease results will appear here after you run a check.";
      empty.append(strong, span);
      list.append(empty);
      return;
    }

    records.slice(0, 6).forEach((record) => {
      const card = document.createElement("article");
      card.className = "history-card";

      const thumb = document.createElement("div");
      thumb.className = "history-thumb";
      if (record.thumbnail) {
        const image = document.createElement("img");
        image.src = record.thumbnail;
        image.alt = `${record.crop || record.type} prediction thumbnail`;
        image.loading = "lazy";
        thumb.append(image);
      } else {
        thumb.textContent = (record.type || "H").slice(0, 1);
      }

      const title = document.createElement("h3");
      title.textContent = record.title || `${record.type} prediction`;

      const meta = document.createElement("p");
      const confidence = Number(record.confidence);
      const confidenceText = Number.isFinite(confidence) && confidence > 0 ? ` - ${confidence.toFixed(2)}%` : "";
      meta.textContent = `${record.crop || "Unknown crop"}${confidenceText}`;

      const date = document.createElement("time");
      date.dateTime = record.createdAt || "";
      date.textContent = record.createdAt ? new Date(record.createdAt).toLocaleString() : "Recent";

      const actions = document.createElement("div");
      actions.className = "history-actions";

      const view = document.createElement("button");
      view.className = "btn btn-outline-primary btn-sm";
      view.type = "button";
      view.textContent = "View";
      view.dataset.historyView = record.id;

      const download = document.createElement("button");
      download.className = "btn btn-outline-secondary btn-sm";
      download.type = "button";
      download.textContent = "Download";
      download.dataset.historyDownload = record.id;

      const remove = document.createElement("button");
      remove.className = "btn btn-outline-danger btn-sm";
      remove.type = "button";
      remove.textContent = "Delete";
      remove.dataset.historyDelete = record.id;

      actions.append(view, download, remove);
      card.append(thumb, title, meta, date, actions);
      list.append(card);
    });
  }

  function normalizeLocationText(value) {
    return String(value || "")
      .trim()
      .toLowerCase()
      .replace(/&/g, "and")
      .replace(/[^a-z0-9]+/g, " ");
  }

  function showLocationMessage(picker, message, tone = "danger") {
    const messageNode = qs("[data-location-message]", picker);
    if (!messageNode) return;
    messageNode.textContent = message;
    messageNode.dataset.tone = tone;
    messageNode.classList.toggle("d-none", !message);
  }

  function setLocationBadge(picker, state) {
    const badge = qs("[data-location-badge]", picker);
    if (!badge) return;
    badge.textContent = state ? state : "";
    badge.classList.toggle("d-none", !state);
  }

  function makeLocationOption(label, onSelect) {
    const option = document.createElement("button");
    option.className = "searchable-option";
    option.type = "button";
    option.role = "option";
    option.textContent = label;
    option.addEventListener("mousedown", (event) => event.preventDefault());
    option.addEventListener("click", () => onSelect(label));
    return option;
  }

  function parseLocationDataset(picker) {
    try {
      const parsed = JSON.parse(picker.dataset.locations || "{}");
      return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
    } catch (error) {
      return {};
    }
  }

  function initializeLocationPicker() {
    const lastStateKey = "harvestify-last-state";

    qsa("[data-location-picker]").forEach((picker) => {
      const locations = parseLocationDataset(picker);
      const states = Object.keys(locations);
      const stateInput = qs("[data-state-search]", picker);
      const cityInput = qs("[data-city-search]", picker);
      const stateValue = qs("[data-state-value]", picker);
      const cityValue = qs("[data-city-value]", picker);
      const stateOptions = qs("[data-state-options]", picker);
      const cityOptions = qs("[data-city-options]", picker);
      const locationButton = qs("[data-use-location]", picker);

      if (!stateInput || !cityInput || !stateValue || !cityValue || !stateOptions || !cityOptions) return;
      if (!states.length) {
        stateInput.disabled = true;
        cityInput.disabled = true;
        if (locationButton) locationButton.disabled = true;
        const debugMode = picker.dataset.debugMode === "true";
        showLocationMessage(
          picker,
          debugMode
            ? "Developer mode: location data was not provided to the page."
            : "Location options are temporarily unavailable. Please refresh the page."
        );
        return;
      }

      function closeOptions() {
        qsa(".searchable-select", picker).forEach((select) => select.classList.remove("open"));
        stateInput.setAttribute("aria-expanded", "false");
        cityInput.setAttribute("aria-expanded", "false");
      }

      function openOptions(input, optionsBox) {
        closeOptions();
        const select = input.closest(".searchable-select");
        if (select) select.classList.add("open");
        input.setAttribute("aria-expanded", "true");
        optionsBox.scrollTop = 0;
      }

      function renderOptions(optionsBox, values, query, onSelect) {
        optionsBox.textContent = "";
        const normalizedQuery = normalizeLocationText(query);
        const matches = values
          .filter((value) => normalizeLocationText(value).includes(normalizedQuery))
          .slice(0, 80);

        if (!matches.length) {
          const empty = document.createElement("div");
          empty.className = "searchable-empty";
          empty.textContent = "No matching location found";
          optionsBox.append(empty);
          return;
        }

        matches.forEach((value) => {
          optionsBox.append(makeLocationOption(value, onSelect));
        });
      }

      function resetCity() {
        cityInput.value = "";
        cityValue.value = "";
        cityInput.disabled = !stateValue.value;
        cityOptions.textContent = "";
      }

      function selectState(state) {
        stateInput.value = state;
        stateValue.value = state;
        storageSet(lastStateKey, state);
        setLocationBadge(picker, state);
        resetCity();
        cityInput.placeholder = "Select Agricultural City";
        showLocationMessage(picker, "");
        closeOptions();
      }

      function selectCity(city) {
        cityInput.value = city;
        cityValue.value = city;
        showLocationMessage(picker, "");
        closeOptions();
      }

      function renderStates(query = "") {
        renderOptions(stateOptions, states, query, selectState);
      }

      function renderCities(query = "") {
        const selectedState = stateValue.value;
        const cities = selectedState && locations[selectedState] ? locations[selectedState] : [];
        renderOptions(cityOptions, cities, query, selectCity);
      }

      function validateExactSelection() {
        const state = states.find((candidate) => candidate === stateValue.value);
        const cityList = state ? locations[state] || [] : [];
        const city = cityList.find((candidate) => candidate === cityValue.value);
        if (!state) {
          showLocationMessage(picker, "Please select your State.");
          stateInput.focus();
          return false;
        }
        if (!city) {
          showLocationMessage(picker, "Please select an Agricultural City.");
          cityInput.focus();
          return false;
        }
        showLocationMessage(picker, "");
        return true;
      }

      renderStates();
      const rememberedState = storageGet(lastStateKey);
      if (rememberedState && states.includes(rememberedState)) {
        selectState(rememberedState);
      }

      stateInput.addEventListener("focus", () => {
        renderStates(stateInput.value);
        openOptions(stateInput, stateOptions);
      });
      stateInput.addEventListener("input", () => {
        stateValue.value = "";
        setLocationBadge(picker, "");
        resetCity();
        renderStates(stateInput.value);
        openOptions(stateInput, stateOptions);
      });
      stateInput.addEventListener("keydown", (event) => {
        const firstOption = qs(".searchable-option", stateOptions);
        if (event.key === "Enter" && firstOption) {
          event.preventDefault();
          firstOption.click();
        }
      });

      cityInput.addEventListener("focus", () => {
        if (!stateValue.value) {
          showLocationMessage(picker, "Please select your State first.");
          stateInput.focus();
          return;
        }
        renderCities(cityInput.value);
        openOptions(cityInput, cityOptions);
      });
      cityInput.addEventListener("input", () => {
        cityValue.value = "";
        renderCities(cityInput.value);
        openOptions(cityInput, cityOptions);
      });
      cityInput.addEventListener("keydown", (event) => {
        const firstOption = qs(".searchable-option", cityOptions);
        if (event.key === "Enter" && firstOption) {
          event.preventDefault();
          firstOption.click();
        }
      });

      picker.addEventListener("focusout", () => {
        setTimeout(() => {
          if (!picker.contains(document.activeElement)) closeOptions();
        }, 120);
      });

      if (locationButton) {
        locationButton.addEventListener("click", () => {
          if (!navigator.geolocation) {
            showLocationMessage(picker, "Unable to detect your location. Please select it manually.");
            return;
          }

          locationButton.disabled = true;
          showLocationMessage(picker, "Detecting your location...", "info");
          navigator.geolocation.getCurrentPosition(
            async (position) => {
              try {
                const { latitude, longitude } = position.coords;
                const response = await fetch(
                  `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${encodeURIComponent(latitude)}&lon=${encodeURIComponent(longitude)}`
                );
                if (!response.ok) throw new Error("Reverse geocoding failed");
                const payload = await response.json();
                const address = payload.address || {};
                const detectedState = address.state || address.region || "";
                const state = states.find(
                  (candidate) => normalizeLocationText(candidate) === normalizeLocationText(detectedState)
                );
                if (!state) {
                  showLocationMessage(picker, "Could not match your current state. Please select it manually.");
                  return;
                }

                selectState(state);
                const cityCandidates = [
                  address.city,
                  address.town,
                  address.village,
                  address.municipality,
                  address.county,
                  address.state_district,
                ].filter(Boolean);
                const cities = locations[state] || [];
                const city = cities.find((candidate) => {
                  const normalizedCandidate = normalizeLocationText(candidate);
                  return cityCandidates.some((detected) => {
                    const normalizedDetected = normalizeLocationText(detected);
                    return normalizedCandidate === normalizedDetected
                      || normalizedCandidate.includes(normalizedDetected)
                      || normalizedDetected.includes(normalizedCandidate);
                  });
                });

                if (city) {
                  selectCity(city);
                  showLocationMessage(picker, "Location filled from your browser position.", "success");
                } else {
                  showLocationMessage(picker, "State detected. Please choose the nearest agricultural city.");
                  cityInput.focus();
                }
              } catch (error) {
                showLocationMessage(picker, "Could not detect location automatically. Please select it manually.");
              } finally {
                locationButton.disabled = false;
              }
            },
            () => {
              locationButton.disabled = false;
              showLocationMessage(picker, "Location permission was denied. Please select State and City manually.");
            },
            { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 }
          );
        });
      }

      picker.validateLocation = validateExactSelection;
    });
  }

  function validateLocationPickers(form) {
    const pickers = qsa("[data-location-picker]", form);
    return pickers.every((picker) => {
      if (typeof picker.validateLocation === "function") {
        return picker.validateLocation();
      }
      return true;
    });
  }

  function showHistoryDetail(record) {
    const detail = qs("[data-history-detail]");
    if (!detail) return;
    detail.classList.remove("d-none");
    detail.textContent = "";

    const title = document.createElement("h3");
    title.className = "section-heading";
    title.textContent = record.title || `${record.type} prediction`;

    const summary = document.createElement("p");
    summary.className = "text-secondary";
    summary.textContent = record.message || `${record.type} result for ${record.crop || "unknown crop"}.`;

    const pre = document.createElement("pre");
    pre.className = "history-json";
    pre.textContent = JSON.stringify(record, null, 2);

    detail.append(title, summary, pre);
    detail.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function downloadHistoryRecord(record) {
    const blob = new Blob([JSON.stringify(record, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `harvestify-${record.type || "prediction"}-${record.id}.json`.toLowerCase();
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  function initializePredictionHistory() {
    savePredictionRecord();
    renderPredictionHistory();

    qsa("[data-clear-history]").forEach((button) => {
      button.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        clearPredictionHistory();
      });
    });

    document.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof Element)) return;

      const clearButton = target.closest("[data-clear-history]");
      if (clearButton) {
        event.preventDefault();
        clearPredictionHistory();
        return;
      }

      const viewButton = target.closest("[data-history-view]");
      const downloadButton = target.closest("[data-history-download]");
      const deleteButton = target.closest("[data-history-delete]");
      if (!viewButton && !downloadButton && !deleteButton) return;

      const id = (viewButton || downloadButton || deleteButton).dataset.historyView
        || (viewButton || downloadButton || deleteButton).dataset.historyDownload
        || (viewButton || downloadButton || deleteButton).dataset.historyDelete;
      const records = readHistory();
      const record = records.find((item) => item.id === id);
      if (!record) return;

      if (viewButton) showHistoryDetail(record);
      if (downloadButton) downloadHistoryRecord(record);
      if (deleteButton) {
        writeHistory(records.filter((item) => item.id !== id));
        renderPredictionHistory();
      }
    });
  }

  function initializeRipples() {
    document.addEventListener("click", (event) => {
      const button = event.target instanceof Element ? event.target.closest(".btn, [data-ripple]") : null;
      if (!button || button.disabled) return;

      const rect = button.getBoundingClientRect();
      const ripple = document.createElement("span");
      ripple.className = "ripple";
      ripple.style.left = `${event.clientX - rect.left}px`;
      ripple.style.top = `${event.clientY - rect.top}px`;
      button.append(ripple);
      setTimeout(() => ripple.remove(), 560);
    });
  }

  function startProgress(form) {
    document.body.classList.add("is-loading");
    const button = form.querySelector('button[type="submit"]');
    const spinner = button ? button.querySelector(".spinner-border") : null;
    if (button) button.setAttribute("disabled", "disabled");
    if (spinner) spinner.classList.remove("d-none");

    const progress = qs("[data-analysis-progress]", form);
    const bar = qs("[data-progress-bar]", form);
    if (!progress || !bar) return;

    progress.classList.remove("d-none");
    const stages = [
      { selector: '[data-progress-step="1"]', width: "34%", delay: 0 },
      { selector: '[data-progress-step="2"]', width: "68%", delay: 500 },
      { selector: '[data-progress-step="3"]', width: "96%", delay: 1000 },
    ];

    stages.forEach((stage) => {
      setTimeout(() => {
        const step = qs(stage.selector, form);
        if (step) step.classList.add("active");
        bar.style.width = stage.width;
      }, stage.delay);
    });
  }

  qsa("[data-loading-form]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!validateLocationPickers(form)) {
        event.preventDefault();
        return;
      }

      if (form.matches("[data-disease-form]")) {
        const hidden = qs("#captured-image-data");
        const input = qs("[data-image-input]");
        const hasUpload = input && input.files && input.files.length > 0;
        const hasCapture = hidden && hidden.value;
        if (!hasUpload && !hasCapture) {
          event.preventDefault();
          setMessage("Please upload or capture a clear plant or leaf image first.");
          return;
        }
        setSuccess("Analyzing image...");
      }
      startProgress(form);
    });
  });

  qsa("[data-image-input]").forEach((input) => {
    input.addEventListener("change", () => {
      const file = input.files && input.files[0];
      handleSelectedFile(file, input);
    });
  });

  function handleSelectedFile(file, input) {
    clearNotifications();
    clearPreview();
    clearCapturedData();

    if (!file) return;

    if (!allowedTypes.has(file.type)) {
      setMessage("Unsupported file type. Please upload JPG, JPEG, PNG, or WEBP.");
      if (input) input.value = "";
      updateFileDetails(null);
      return;
    }

    if (file.size > maxUploadBytes()) {
      setMessage(`File is too large. Maximum size is ${formatBytes(maxUploadBytes())}.`);
      if (input) input.value = "";
      updateFileDetails(null);
      return;
    }

    updateFileDetails(file);
    const reader = new FileReader();
    reader.onload = () => {
      showPreview(reader.result, {
        source: "Uploaded image",
        name: file.name,
        timestamp: "-",
      });
    };
    reader.onerror = () => {
      setMessage("Image could not be read. Please upload a different file.");
    };
    reader.readAsDataURL(file);
  }

  qsa("[data-upload-zone]").forEach((zone) => {
    const input = qs("[data-image-input]");
    ["dragenter", "dragover"].forEach((eventName) => {
      zone.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.add("drag-over");
      });
    });
    ["dragleave", "drop"].forEach((eventName) => {
      zone.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.remove("drag-over");
      });
    });
    zone.addEventListener("drop", (event) => {
      const file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
      if (!file) return;
      if (input && window.DataTransfer) {
        const dataTransfer = new DataTransfer();
        dataTransfer.items.add(file);
        input.files = dataTransfer.files;
      }
      handleSelectedFile(file, input);
    });
  });

  qsa("[data-input-method]").forEach((radio) => {
    radio.addEventListener("change", () => {
      if (radio.checked) setInputMethod(radio.value);
    });
  });

  const facingSelect = qs("[data-camera-facing]");
  if (facingSelect) {
    facingSelect.addEventListener("change", () => {
      cameraState.facingMode = facingSelect.value;
      if (cameraState.stream) openCamera();
    });
  }

  const openButton = qs("[data-camera-open]");
  if (openButton) openButton.addEventListener("click", openCamera);

  const captureButton = qs("[data-camera-capture]");
  if (captureButton) captureButton.addEventListener("click", captureCameraFrame);

  const switchButton = qs("[data-camera-switch]");
  if (switchButton) switchButton.addEventListener("click", switchCamera);

  const closeButton = qs("[data-camera-close]");
  if (closeButton) closeButton.addEventListener("click", stopCamera);

  const retakeButton = qs("[data-camera-retake]");
  if (retakeButton) {
    retakeButton.addEventListener("click", () => {
      resetDiseaseImageState();
      clearUploadInput();
      openCamera();
    });
  }

  const useCaptureButton = qs("[data-camera-use]");
  if (useCaptureButton) {
    useCaptureButton.addEventListener("click", () => {
      const hidden = qs("#captured-image-data");
      if (!hidden || !hidden.value) {
        setMessage("Capture an image before using it.");
        return;
      }
      setSuccess("Captured image selected for analysis.");
      setSubmitEnabled(true);
    });
  }

  const clearImageButton = qs("[data-clear-image]");
  if (clearImageButton) {
    clearImageButton.addEventListener("click", () => {
      resetDiseaseImageState();
      clearUploadInput();
      stopCamera();
    });
  }

  qsa("[data-preview-reset]").forEach((button) => {
    button.addEventListener("click", () => {
      resetDiseaseImageState();
      clearUploadInput();
      stopCamera();
    });
  });

  initializeTheme();
  initializeRipples();
  initializeLocationPicker();
  initializePredictionHistory();

  window.addEventListener("pagehide", stopCamera);
  window.addEventListener("beforeunload", stopCamera);
})();
