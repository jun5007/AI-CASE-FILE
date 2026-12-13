const state = {
  caseData: null,
  sessionId: null,
  evidence: [],
  progress: { found: 0, total: 5 },
  reportCompleted: false,
  initialized: false,
  agentRequestVersion: 0,
  agentLoading: false,
  busy: { inspection: false, chat: false, report: false },
};

const byId = (id) => document.getElementById(id);

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = Array.isArray(body.detail)
      ? body.detail.map((item) =>
          `${item.loc?.slice(-1)[0] || "입력"}: ${item.msg}`
        ).join(" / ")
      : body.detail;

    const error = new Error(
      detail || `요청 실패 (${response.status})`
    );

    error.status = response.status;
    throw error;
  }
  return response.json();
}

async function bootstrap() {
  try {
    const [cases, health] = await Promise.all([api("/api/cases"), api("/api/health")]);
    if (!cases.length) throw new Error("사용 가능한 사건이 없습니다.");
    state.caseData = cases[0];
    const payload = await restoreOrCreateSession(state.caseData.id);
    state.sessionId = payload.session.id;
    renderCase(state.caseData);
    renderProviderStatus(health);
    (payload.evidence || []).forEach(addEvidence);
    updateProgress(payload.progress);
    restoreReportDraft();
    const reports = payload.session.investigation_reports || [];
    state.reportCompleted = reports.length > 0;
    state.initialized = true;
    byId("new-game-button").disabled = false;
    if (!state.reportCompleted) void loadSceneObservation();
    if (reports.length) {
      const latest = reports[reports.length - 1];
      renderReportResult(latest);
      renderTruthTimeline(latest.truth_timeline);
      clearReportDraft();
      byId("scene-observation-status").textContent = "수사 종료";
    }
    updateReportReadiness();
  } catch (error) {
    byId("inspection-result").textContent = `초기화 오류: ${error.message}`;
  }
}

function sessionStorageKey(caseId) {
  return `ai-case-file-3:session:${caseId}`;
}

function draftStorageKey() {
  return `ai-case-file-3:report-draft:${state.sessionId}`;
}

async function restoreOrCreateSession(caseId) {
  const key = sessionStorageKey(caseId);
  const storedId = sessionStorage.getItem(key);
  if (storedId) {
    try {
      const restored = await api(`/api/sessions/${storedId}`);
      if (restored.case.id === caseId) return restored;
    } catch (error) {
      if (error.status !== 404) throw error;
      sessionStorage.removeItem(key);
    }
  }
  const created = await api("/api/sessions", {
    method: "POST",
    body: JSON.stringify({ case_id: caseId }),
  });
  sessionStorage.setItem(key, created.session.id);
  return created;
}

function renderProviderStatus(health) {
  const suspect = health.suspect_dialogue || {};
  const detective = health.detective_dialogue || {};
  const judge = health.independent_judge || {};
  const vision = health.vlm || {};
  const external = [suspect, detective, judge, vision].some((item) => (
    item.external_calls_enabled || item.remote?.external_calls_enabled
  ));
  byId("provider-status").textContent = [
    `용의자 ${suspect.provider || "rules"}`,
    `한별 ${detective.provider || "rules"}`,
    `Judge ${judge.mode || judge.provider || "disabled"}`,
    `Vision ${vision.mode || "metadata"}`,
    `외부 호출 ${external ? "ON" : "OFF"}`,
  ].join(" · ");
}

function renderCase(caseData) {
  byId("case-title").textContent = caseData.title;
  byId("case-subtitle").textContent = caseData.subtitle;
  byId("case-briefing").textContent = caseData.briefing;
  byId("scene-image").src = caseData.image;
  const sceneWrap = byId("scene-wrap");
  caseData.hotspots.forEach((hotspot, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "hotspot";
    button.setAttribute("aria-label", `조사 가능 영역 ${index + 1}`);
    button.dataset.x = String(hotspot.x + hotspot.width / 2);
    button.dataset.y = String(hotspot.y + hotspot.height / 2);
    Object.assign(button.style, {
      left: `${hotspot.x * 100}%`,
      top: `${hotspot.y * 100}%`,
      width: `${hotspot.width * 100}%`,
      height: `${hotspot.height * 100}%`,
    });
    sceneWrap.append(button);
  });
  const target = byId("chat-target");
  const culprit = byId("culprit-select");
  const contradictionSuspects = [
    byId("contradiction-suspect-1"),
    byId("contradiction-suspect-2"),
  ];
  const alternatives = byId("alternative-suspects");
  alternatives.replaceChildren();
  caseData.suspects.forEach((suspect) => {
    target.add(new Option(`${suspect.name} 심문`, `suspect:${suspect.id}`));
    culprit.add(new Option(`${suspect.name} · ${suspect.role}`, suspect.id));
    contradictionSuspects.forEach((select) => {
      select.add(new Option(suspect.name, suspect.id));
    });
    const label = document.createElement("label");
    label.className = "evidence-check alternative-check";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.name = "alternative-suspect";
    checkbox.value = suspect.id;
    const text = document.createElement("span");
    text.textContent = `${suspect.name} · ${suspect.role}`;
    label.append(checkbox, text);
    alternatives.append(label);
  });
  culprit.addEventListener("change", syncAlternativeChoices);
  target.addEventListener("change", renderSelectedAgent);
  renderSelectedAgent();
}

function selectedAgent() {
  const selected = byId("chat-target").value;
  if (selected.startsWith("suspect:")) {
    const suspectId = selected.split(":")[1];
    const suspect = state.caseData.suspects.find((item) => item.id === suspectId);
    return { id: suspectId, speaker: suspect?.name || "용의자", suspect };
  }
  if (selected === "mentor") {
    return { id: "detective-hanbyeol", speaker: "소년 탐정 한별", suspect: null };
  }
  return { id: "legacy-investigator", speaker: "AI 수사관", suspect: null };
}

async function renderSelectedAgent() {
  if (!state.caseData || !state.sessionId) return;
  const agent = selectedAgent();
  const requestVersion = ++state.agentRequestVersion;
  const sessionId = state.sessionId;
  state.agentLoading = true;
  updateReportReadiness();
  byId("chat-form").querySelector(
    'button[type="submit"]'
  ).disabled = true;
  byId("chat-log").replaceChildren();
  const profile = byId("agent-profile");
  const strong = document.createElement("strong");
  const description = document.createElement("span");
  strong.textContent = agent.speaker;
  description.textContent = agent.suspect
    ? `${agent.suspect.role} · ${agent.suspect.public_profile}`
    : agent.id === "detective-hanbyeol"
      ? "사용자의 추리를 먼저 듣고, 명시적으로 요청할 때만 힌트를 제공합니다."
      : "기존 규칙 기반 수사관입니다.";
  profile.replaceChildren(strong, description);
  byId("vn-speaker-name").textContent = agent.speaker;
  byId("vn-speech-text").textContent = agent.id === "detective-hanbyeol"
    ? "확인된 기록을 함께 살펴볼까요?"
    : "질문을 입력해 대화를 시작하세요.";
  byId("vn-stage").dataset.agent = agent.id;

  const portraits = {
    "소년 탐정 한별": "hanbyeol.png",
    "윤서진": "yoon-seojin.png",
    "박민호": "park-minho.png",
    "최하린": "choi-harin.png",
  };
  const portrait = byId("vn-character-image");
  const artLabel = byId("vn-art-label");
  const artBox = byId("vn-character-art");
  portrait.hidden = true;
  artLabel.hidden = false;
  artLabel.textContent = `${agent.speaker} · 일러스트 준비 중`;
  artBox.classList.remove("has-art");

  portrait.onload = () => {
    portrait.hidden = false;
    artLabel.hidden = true;
    artBox.classList.add("has-art");
  };
  portrait.onerror = () => {
    portrait.hidden = true;
    artLabel.hidden = false;
    artBox.classList.remove("has-art");
  };

  const filename = portraits[agent.speaker];
  if (filename) portrait.src = `/static/assets/${filename}`;

  byId("hint-toggle").hidden = agent.id !== "detective-hanbyeol";
  byId("hint-requested").checked = false;
  try {
    const memory = await api(`/api/sessions/${state.sessionId}/agents/${agent.id}/memory`);
    if (
      requestVersion !== state.agentRequestVersion ||
      sessionId !== state.sessionId ||
      agent.id !== selectedAgent().id
    ) return;

    const log = byId("chat-log");
    log.replaceChildren();
    if (!memory.turns.length) {
      const empty = document.createElement("div");
      empty.className = "message assistant";
      const text = agent.suspect
        ? `${agent.speaker}에게 자유롭게 질문해 보세요. 현재 응답 모드는 답변 메타데이터에 표시됩니다.`
        : "대화를 시작해 보세요.";
      empty.innerHTML = `<strong></strong><p></p>`;
      empty.querySelector("strong").textContent = agent.speaker;
      empty.querySelector("p").textContent = text;
      log.append(empty);
      return;
    }
    memory.turns.forEach((turn) => {
      appendMessage(
        turn.role === "user" ? "나" : memory.speaker,
        turn.content,
        turn.role === "user" ? "user" : "assistant",
      );
    });
  } catch (error) {
    if (requestVersion === state.agentRequestVersion) {
      appendMessage("시스템", error.message, "assistant");
    }
  } finally {
    if (requestVersion === state.agentRequestVersion) {
      state.agentLoading = false;
      byId("chat-form").querySelector(
        'button[type="submit"]'
      ).disabled = state.reportCompleted || state.busy.chat;
      updateReportReadiness();
    }
  }
}

byId("scene-wrap").addEventListener("click", async (event) => {
  if (
    !state.sessionId || state.busy.inspection ||
    state.busy.report || state.reportCompleted
  ) return;

  if (sceneObservationBusy) {
    byId("inspection-result").textContent =
      "전체 현장 AI 분석이 진행 중입니다. 완료 후 증거를 조사해 주세요.";
    return;
  }
  const image = byId("scene-image");
  const rect = image.getBoundingClientRect();
  let x;
  let y;
  if (event.target.classList.contains("hotspot")) {
    x = Number(event.target.dataset.x);
    y = Number(event.target.dataset.y);
  } else if (event.target.id === "scene-image") {
    x = (event.clientX - rect.left) / rect.width;
    y = (event.clientY - rect.top) / rect.height;
  } else {
    return;
  }
  showPulse(x * rect.width, y * rect.height);
  state.busy.inspection = true;
  updateReportReadiness();
  byId("scene-wrap").setAttribute("aria-busy", "true");
  try {
    const result = await api(`/api/sessions/${state.sessionId}/inspect`, {
      method: "POST",
      body: JSON.stringify({ x, y }),
    });
    showInspection(result);
    if (result.evidence && result.new) addEvidence(result.evidence);
    updateProgress({ found: result.progress, total: result.total });
  } catch (error) {
    showInspection({ message: error.message });
  } finally {
    state.busy.inspection = false;
    byId("scene-wrap").removeAttribute("aria-busy");
    updateReportReadiness();
  }
});

function showPulse(x, y) {
  const pulse = byId("click-pulse");
  pulse.style.left = `${x}px`;
  pulse.style.top = `${y}px`;
  pulse.style.display = "block";
  pulse.style.animation = "none";
  void pulse.offsetWidth;
  pulse.style.animation = "pulse .65s ease-out";
  setTimeout(() => { pulse.style.display = "none"; }, 650);
}

function showInspection(result) {
  const panel = byId("inspection-result");
  panel.className = "inspection-result";
  if (result.locked) panel.classList.add("locked");
  if (result.evidence) panel.classList.add("success");
  panel.replaceChildren();
  const summary = document.createElement("p");
  summary.textContent = result.message || "";
  panel.append(summary);
  if (result.visual_analysis) {
    const analysis = result.visual_analysis;
    const grid = document.createElement("div");
    grid.className = "visual-analysis-grid";

    const cropSection = document.createElement("section");
    cropSection.className = "visual-analysis-card crop-card";
    const cropTitle = document.createElement("h4");
    cropTitle.textContent = "조사 대상 이미지";
    const cropImage = document.createElement("img");
    cropImage.src = analysis.crop_url;
    cropImage.alt = "선택한 현장 영역의 서버 검증 crop";
    cropSection.append(cropTitle, cropImage);

    const aiSection = document.createElement("section");
    aiSection.className = "visual-analysis-card";
    const aiTitle = document.createElement("h4");
    const modeLabel = analysis.actual_model
      ? "실제 VLM"
      : analysis.mode === "mock"
        ? "Mock VLM"
        : analysis.mode === "fallback"
          ? "VLM 실패 · metadata fallback"
          : "서버 metadata · 모델 미실행";
    aiTitle.textContent = `AI 이미지 관찰 — ${modeLabel}`;
    const meta = document.createElement("small");
    meta.textContent = `${analysis.provider} · ${analysis.model} · ${analysis.validation_status}`;
    aiSection.append(aiTitle, meta);
    (analysis.observations || []).forEach((item) => {
      const observation = document.createElement("div");
      observation.className = "visual-observation";
      const description = document.createElement("p");
      description.textContent = item.object_description;
      const detail = document.createElement("p");
      const features = (item.visible_features || []).join(", ") || "별도 특징 없음";
      const visibleText = (item.visible_text || []).join(", ") || "판독된 문자 없음";
      detail.textContent = `특징: ${features} · 상태: ${item.condition} · 문자: ${visibleText} · 확실성 표현: ${item.certainty}`;
      observation.append(description, detail);
      aiSection.append(observation);
    });
    if (!(analysis.observations || []).length) {
      const legacy = document.createElement("p");
      legacy.textContent = analysis.observation;
      aiSection.append(legacy);
    }
    (analysis.limitations || []).forEach((item) => {
      const limitation = document.createElement("p");
      limitation.className = "analysis-limitation";
      limitation.textContent = `한계: ${item}`;
      aiSection.append(limitation);
    });
    grid.append(cropSection, aiSection);
    panel.append(grid);
  }
  if (result.evidence) {
    const verified = document.createElement("section");
    verified.className = "visual-analysis-card verified-evidence";
    const title = document.createElement("h4");
    title.textContent = "서버에서 확인된 증거 기록";
    const detail = document.createElement("p");
    detail.textContent = result.evidence.detail;
    const notice = document.createElement("small");
    notice.textContent = "이 정보와 증거 해금은 VLM 출력이 아니라 Python 사건 엔진이 결정합니다.";
    verified.append(title, detail, notice);
    panel.append(verified);
  } else if (result.observation) {
    const metadata = document.createElement("p");
    metadata.textContent = result.observation;
    panel.append(metadata);
  }
  if (result.evidence) {
    const reasoning = document.createElement("p");
    reasoning.className = "reasoning-note";
    reasoning.textContent = "나의 추론: 관찰과 확정 기록을 구분해 최종 수사 보고서에 근거를 작성하세요.";
    panel.append(reasoning);
  }
}

function addEvidence(evidence) {
  if (state.evidence.some((item) => item.id === evidence.id)) return;
  state.evidence.push(evidence);
  const list = byId("evidence-list");
  if (state.evidence.length === 1) list.innerHTML = "";
  const card = document.createElement("article");
  card.className = "evidence-card";
  card.innerHTML = `<small>EVIDENCE ${String(state.evidence.length).padStart(2, "0")}</small><h4></h4><p></p>`;
  card.querySelector("h4").textContent = evidence.title;
  card.querySelector("p").textContent = evidence.summary;
  list.prepend(card);

  const solveList = byId("solve-evidence");
  if (state.evidence.length === 1) solveList.innerHTML = "";
  const label = document.createElement("label");
  label.className = "evidence-check";
  const checkbox = document.createElement("input");
  checkbox.type = "checkbox";
  checkbox.name = "evidence";
  checkbox.value = evidence.id;
  const text = document.createElement("span");
  text.textContent = evidence.title;
  label.append(checkbox, text);
  solveList.append(label);

  [byId("contradiction-evidence-1"), byId("contradiction-evidence-2")]
    .forEach((select) => select.add(new Option(evidence.title, evidence.id)));
}

function syncAlternativeChoices() {
  const selectedCulprit = byId("culprit-select").value;
  document.querySelectorAll('input[name="alternative-suspect"]').forEach((input) => {
    input.disabled = input.value === selectedCulprit;
    if (input.disabled) input.checked = false;
  });
}

function updateProgress(progress) {
  state.progress = {
    found: Number(progress.found),
    total: Number(progress.total),
  };

  byId("progress-count").textContent =
    `${state.progress.found} / ${state.progress.total}`;

  const bar = byId("investigation-progress");
  bar.max = state.progress.total || 5;
  bar.value = state.progress.found;

  updateReportReadiness();
}

function saveReportDraft() {
  if (!state.sessionId) return;
  const draft = {
    culprit_id: byId("culprit-select").value,
    evidence_ids: [...document.querySelectorAll('input[name="evidence"]:checked')]
      .map((input) => input.value),
    reasoning: byId("reasoning-input").value,
    contradiction_analysis: byId("contradiction-input").value,
    contradiction_links: [1, 2].map((index) => ({
      suspect_id: byId(`contradiction-suspect-${index}`).value,
      evidence_id: byId(`contradiction-evidence-${index}`).value,
    })),
    alternative_suspect_ids: [
      ...document.querySelectorAll('input[name="alternative-suspect"]:checked'),
    ].map((input) => input.value),
    alternative_analysis: byId("alternative-input").value,
  };
  sessionStorage.setItem(draftStorageKey(), JSON.stringify(draft));
}

function restoreReportDraft() {
  if (!state.sessionId) return;
  const raw = sessionStorage.getItem(draftStorageKey());
  if (!raw) return;
  try {
    const draft = JSON.parse(raw);
    byId("culprit-select").value = draft.culprit_id || "";
    byId("reasoning-input").value = draft.reasoning || "";
    byId("contradiction-input").value = draft.contradiction_analysis || "";
    byId("alternative-input").value = draft.alternative_analysis || "";
    document.querySelectorAll('input[name="evidence"]').forEach((input) => {
      input.checked = (draft.evidence_ids || []).includes(input.value);
    });
    document.querySelectorAll('input[name="alternative-suspect"]').forEach((input) => {
      input.checked = (draft.alternative_suspect_ids || []).includes(input.value);
    });
    (draft.contradiction_links || []).slice(0, 2).forEach((item, index) => {
      byId(`contradiction-suspect-${index + 1}`).value = item.suspect_id || "";
      byId(`contradiction-evidence-${index + 1}`).value = item.evidence_id || "";
    });
    syncAlternativeChoices();
  } catch (_error) {
    sessionStorage.removeItem(draftStorageKey());
  }
}

function clearReportDraft() {
  if (state.sessionId) sessionStorage.removeItem(draftStorageKey());
}

byId("solve-form").addEventListener("input", () => {
  saveReportDraft();
  updateReportReadiness();
});

byId("solve-form").addEventListener("change", () => {
  saveReportDraft();
  updateReportReadiness();
});

byId("chat-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = byId("chat-input");
  const message = input.value.trim();
  if (
    !message || !state.sessionId ||
    state.busy.chat || state.agentLoading ||
    state.busy.report || state.reportCompleted
  ) return;
  appendMessage("나", message, "user");
  input.value = "";
  const selected = byId("chat-target").value;
  const [target, suspectId] = selected.startsWith("suspect:")
    ? ["suspect", selected.split(":")[1]]
    : [selected, null];
  const hintRequested = target === "mentor" && byId("hint-requested").checked;
  const submitButton = byId("chat-form").querySelector('button[type="submit"]');
  state.busy.chat = true;
  updateReportReadiness();
  byId("chat-form").setAttribute("aria-busy", "true");
  submitButton.disabled = true;
  submitButton.textContent = "응답 기다리는 중…";
  byId("chat-target").disabled = true;
  try {
    const result = await api(`/api/sessions/${state.sessionId}/chat`, {
      method: "POST",
      body: JSON.stringify({ message, target, suspect_id: suspectId, hint_requested: hintRequested }),
    });
    byId("hint-requested").checked = false;
    const meta = buildChatTechnicalInfo(result, target);
    appendMessage(result.speaker, result.reply, "assistant", meta);

    if (target === "mentor") {
      renderChatVisualObservation(result);
    }
  } catch (error) {
    appendMessage("시스템", error.message, "assistant");
  } finally {
    state.busy.chat = false;
    byId("chat-form").removeAttribute("aria-busy");
    submitButton.disabled = false;
    submitButton.textContent = "질문하기";
    byId("chat-target").disabled = state.reportCompleted;
    updateReportReadiness();
  }
});

function appendMessage(speaker, content, className, meta = "") {
  const log = byId("chat-log");
  const message = document.createElement("div");
  message.className = `message ${className}`;
  const strong = document.createElement("strong");
  const paragraph = document.createElement("p");
  strong.textContent = speaker;
  paragraph.textContent = content;
  message.append(strong, paragraph);
  if (meta) {
    const details = document.createElement("details");
    details.className = "message-technical";
    const summary = document.createElement("summary");
    summary.textContent = "AI 응답 정보";
    const small = document.createElement("small");
    small.className = "message-meta";
    small.textContent = meta;
    details.append(summary, small);
    message.append(details);
  }
  log.append(message);
  log.scrollTop = log.scrollHeight;
  if (className === "user") {
    byId("vn-speech-text").textContent = "응답을 기다리는 중…";
  } else {
    byId("vn-speaker-name").textContent = speaker;
    byId("vn-speech-text").textContent = content;
  }
}

byId("solve-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (
    state.busy.report ||
    state.reportCompleted ||
    !updateReportReadiness()
  ) return;

  const confirmed = window.confirm(
    "보고서는 한 번만 제출할 수 있습니다. 사건 해결 조건을 충족한 경우에만 세부 평가와 정답 타임라인이 공개됩니다. 제출하시겠습니까?",
  );
  if (!confirmed) return;
  const evidenceIds = [...document.querySelectorAll('input[name="evidence"]:checked')]
    .map((input) => input.value);
  const culpritId = byId("culprit-select").value;
  const contradictionLinks = [1, 2].map((index) => ({
    suspect_id: byId(`contradiction-suspect-${index}`).value,
    evidence_id: byId(`contradiction-evidence-${index}`).value,
  })).filter((item) => item.suspect_id && item.evidence_id);
  const alternativeSuspectIds = [
    ...document.querySelectorAll('input[name="alternative-suspect"]:checked'),
  ].map((input) => input.value).filter((id) => id !== culpritId);
  const submitButton = byId("solve-form").querySelector('button[type="submit"]');
  state.busy.report = true;
  byId("solve-form").setAttribute("aria-busy", "true");
  submitButton.disabled = true;
  submitButton.textContent = "보고서 제출 중…";
  try {
    const result = await api(`/api/sessions/${state.sessionId}/report`, {
      method: "POST",
      body: JSON.stringify({
        culprit_id: culpritId,
        evidence_ids: evidenceIds,
        reasoning: byId("reasoning-input").value.trim(),
        contradiction_analysis: byId("contradiction-input").value.trim(),
        contradiction_links: contradictionLinks,
        alternative_analysis: byId("alternative-input").value.trim(),
        alternative_suspect_ids: alternativeSuspectIds,
      }),
    });
    state.reportCompleted = true;
    renderReportResult(result);
    renderTruthTimeline(
      result.verdict.solved ? result.truth_timeline : null
    );
    clearReportDraft();
  } catch (error) {
    const panel = byId("solve-result");
    panel.className = "solve-result failure";
    panel.textContent = error.message;
    submitButton.disabled = false;
  } finally {
    state.busy.report = false;
    byId("solve-form").removeAttribute("aria-busy");
    updateReportReadiness();
  }
});

function renderReportResult(result) {
  const panel = byId("solve-result");
  panel.className = `solve-result report-result ${result.verdict.solved ? "success" : "failure"}`;
  panel.replaceChildren();

  const verdictTitle = document.createElement("h4");
  verdictTitle.textContent = "사건 판정";
  const verdictText = document.createElement("p");
  verdictText.textContent = result.verdict.solved && result.verdict.rationale
    ? `${result.verdict.message} ${result.verdict.rationale}`
    : result.verdict.message;
  panel.append(verdictTitle, verdictText);

  const scoreTitle = document.createElement("h4");
  scoreTitle.textContent = "객관적 수사 보고서 평가";
  const scoreText = document.createElement("p");
  scoreText.textContent = result.evaluation.verified_score == null
    ? "사건 보호를 위해 세부 평가 점수 공개가 보류되었습니다."
    : `${result.evaluation.verified_score} / ${result.evaluation.verified_max}점 · 자연어 논리 평가 ${result.evaluation.pending_points}점 미채점 · 종합 100점 미산출`;
  panel.append(scoreTitle, scoreText);

  const categoryList = document.createElement("ul");
  Object.entries(result.evaluation.categories).forEach(([key, category]) => {
    const item = document.createElement("li");
    const score = category.status === "DEFERRED"
      ? "공개 보류"
      : category.score == null
        ? "미평가"
        : `${category.score}/${category.max_score}`;
    item.textContent = `${categoryLabel(key)}: ${score} (${category.status})`;
    categoryList.append(item);
  });
  panel.append(categoryList);
  appendFeedbackSection(panel, "확인된 증거 관계", result.evaluation.confirmed_evidence_relations.map((item) => item.description));
  appendFeedbackSection(panel, "지목 가설에 대한 증거", result.evaluation.claim_assessments.map((item) => item.description));
  appendFeedbackSection(panel, "확인된 모순", result.evaluation.confirmed_contradictions.map((item) => item.feedback));
  appendFeedbackSection(panel, "근거가 부족하거나 미평가인 주장", result.evaluation.unsupported_claims);
  appendFeedbackSection(panel, "검토하지 않은 대안", result.evaluation.unreviewed_alternatives);
  appendFeedbackSection(panel, "다음 사건에서 개선할 점", result.evaluation.next_steps);

  const feedbackTitle = document.createElement("h4");
  feedbackTitle.textContent = "규칙 기반 보고서 피드백";
  const feedbackMeta = document.createElement("p");
  feedbackMeta.className = "feedback-meta";
  feedbackMeta.textContent = `${result.feedback.mode} · ${result.feedback.provider} · ${result.feedback.model} · ${result.feedback.validation_status} · 논리 점수 ${result.feedback.logical_status}`;
  panel.append(feedbackTitle, feedbackMeta);
  appendFeedbackSection(panel, "핵심 주장", result.feedback.core_claims);
  appendFeedbackSection(panel, "발견 증거와 연결되는 부분", result.feedback.grounded_points.map((item) => `${item.text} [${item.evidence_ids.join(", ")}]`));
  appendFeedbackSection(panel, "근거가 충분하지 않은 주장", result.feedback.unsupported_claims);
  appendFeedbackSection(panel, "사실과 추측을 구분할 부분", result.feedback.fact_speculation_issues);
  appendFeedbackSection(panel, "추가 대안 질문", result.feedback.alternative_questions);
  appendFeedbackSection(panel, "다음 추리 개선 질문", result.feedback.improvement_questions);
  const feedbackNotice = document.createElement("p");
  feedbackNotice.className = "feedback-notice";
  feedbackNotice.textContent = "이 피드백은 공식 평가 점수를 변경하지 않습니다. 검증 점수의 공개 여부는 서버의 사건 보호 정책에 따릅니다.";
  panel.append(feedbackNotice);

  renderJudgeAnalysis(panel, result.judge_analysis);
  byId("solve-form").querySelectorAll("input, select, textarea, button").forEach((control) => {
    control.disabled = true;
  });
  byId("solve-form").querySelector('button[type="submit"]').textContent = "제출 완료";
}

function renderJudgeAnalysis(panel, analysis) {
  const title = document.createElement("h4");
  title.textContent = analysis?.publication_mode === "generalized_feedback"
    ? "AI 수사 보고서 개선 조언"
    : "AI Judge · 정성적 추론 분석";
  panel.append(title);
  if (!analysis) {
    const unavailable = document.createElement("p");
    unavailable.className = "feedback-notice";
    unavailable.textContent = "LLM 추론 분석 결과가 없습니다. 기존 Python 평가와 사건 결과는 유지됩니다.";
    panel.append(unavailable);
    return;
  }
  const meta = document.createElement("p");
  meta.className = "feedback-meta";
  meta.textContent = analysis.publication_mode === "generalized_feedback"
    ? analysis.source_actual_model
      ? `실제 AI 분석 기반 일반화 조언 · ${analysis.source_model}`
      : "규칙 기반 일반 조언"
    : `${analysis.mode} · ${analysis.provider} · ${analysis.model} · ${analysis.validation_status}`;
  const summary = document.createElement("p");
  summary.textContent = analysis.summary;
  panel.append(meta, summary);
  if (analysis.feedback_labels?.length) {
    appendFeedbackSection(
      panel,
      "추론 검토 항목",
      analysis.feedback_labels
    );
  }
  appendFeedbackSection(panel, "잘한 점", analysis.strengths.map((item) => item.feedback));
  appendFeedbackSection(panel, "근거가 부족하거나 보완할 점", analysis.improvements.map((item) => item.feedback));
  appendFeedbackSection(
    panel,
    "논리적 문제",
    analysis.reasoning_issues.map((item) => `${item.explanation} — “${item.report_excerpt}”`),
  );
  appendFeedbackSection(panel, "사고력 개선 방법", [analysis.practice_advice]);
  const notice = document.createElement("p");
  notice.className = "feedback-notice";
  notice.textContent = "AI Judge는 사고 과정에 대한 비점수 피드백을 제공합니다. 범인 판정과 Python 공식 평가 점수를 변경하지 않습니다.";
  panel.append(notice);
}

function renderTruthTimeline(timeline) {
  if (!timeline || !Array.isArray(timeline.steps)) {
    byId("truth-timeline").hidden = true;
    byId("truth-step-list").replaceChildren();
    return;
  }
  const section = byId("truth-timeline");
  const list = byId("truth-step-list");
  byId("truth-title").textContent = timeline.title;
  list.replaceChildren();

  timeline.steps.forEach((step) => {
    const card = document.createElement("article");
    card.className = "truth-step-card";

    const visual = document.createElement("div");
    visual.className = `truth-visual ${step.image_path ? "has-image" : "evidence-only"}`;
    visual.setAttribute("role", "img");
    visual.setAttribute("aria-label", step.image_alt);
    if (step.image_path) {
      visual.style.backgroundImage = `url(${JSON.stringify(step.image_path).slice(1, -1)})`;
      if (step.image_crop) {
        const crop = step.image_crop;
        visual.style.backgroundSize = `${100 / crop.width}% ${100 / crop.height}%`;
        visual.style.backgroundPosition = `${crop.x / (1 - crop.width) * 100}% ${crop.y / (1 - crop.height) * 100}%`;
      }
    } else {
      visual.textContent = "직접 대응 이미지 없음\n증거·진술 카드로 설명";
    }
    const source = document.createElement("small");
    source.className = "truth-image-source";
    source.textContent = step.image_source;
    visual.append(source);

    const copy = document.createElement("div");
    copy.className = "truth-step-copy";
    const meta = document.createElement("div");
    meta.className = "truth-step-meta";
    const number = document.createElement("strong");
    number.textContent = `STEP ${String(step.step).padStart(2, "0")}`;
    const time = document.createElement("span");
    time.textContent = step.time_label;
    time.dataset.kind = step.time_kind;
    meta.append(number, time);
    const title = document.createElement("h3");
    title.textContent = step.title;
    const description = document.createElement("p");
    description.textContent = step.description;
    const evidence = document.createElement("div");
    evidence.className = "truth-evidence-links";
    step.evidence.forEach((item) => {
      const chip = document.createElement("span");
      chip.textContent = item.title;
      chip.title = item.id;
      evidence.append(chip);
    });
    const keyFact = document.createElement("p");
    keyFact.className = "truth-key-fact";
    keyFact.textContent = `놓치기 쉬운 핵심: ${step.key_fact}`;
    copy.append(meta, title, description, evidence, keyFact);
    card.append(visual, copy);
    list.append(card);
  });
  section.hidden = false;
  section.scrollIntoView({ behavior: "smooth", block: "start" });
}

function categoryLabel(key) {
  return ({
    evidence_identification: "객관적 증거 식별",
    contradiction_detection: "진술과 증거의 연결",
    logical_reasoning: "논리적 근거 제시",
    alternative_review: "대안 가설 검토",
  })[key] || key;
}

function appendFeedbackSection(panel, title, items) {
  const heading = document.createElement("h4");
  heading.textContent = title;
  panel.append(heading);
  const list = document.createElement("ul");
  if (!items.length) {
    const empty = document.createElement("li");
    empty.textContent = "해당 항목이 없습니다.";
    list.append(empty);
  } else {
    items.forEach((value) => {
      const item = document.createElement("li");
      item.textContent = value;
      list.append(item);
    });
  }
  panel.append(list);
}


let sceneObservationBusy = false;

async function loadSceneObservation() {
  if (
    !state.sessionId || sceneObservationBusy ||
    state.reportCompleted
  ) return;

  const sessionId = state.sessionId;
  const status = byId("scene-observation-status");
  const content = byId("scene-observation-content");
  const panel = byId("scene-observation-panel");
  const retry = byId("scene-observation-retry");

  sceneObservationBusy = true;
  updateReportReadiness();
  panel.setAttribute("aria-busy", "true");
  status.textContent = "Qwen3-VL 분석 중...";
  status.dataset.state = "loading";
  retry.hidden = true;
  content.replaceChildren();

  const loading = document.createElement("p");
  loading.textContent =
    "AI가 현장 이미지를 관찰하고 있습니다. 분석 완료 후 증거를 조사해 주세요.";
  content.append(loading);

  try {
    const result = await api(
      `/api/sessions/${sessionId}/scene-observation`,
      { method: "POST" }
    );

    if (state.sessionId !== sessionId) return;

    if (
      result.status !== "ACCEPTED_UNVERIFIED" ||
      result.actual_model !== true ||
      result.verified_evidence !== false
    ) {
      throw new Error("현장 분석 결과를 제공할 수 없습니다.");
    }

    const visual = result.visual_analysis;

    if (
      !visual ||
      visual.provider !== "local_qwen_vl" ||
      visual.mode !== "vlm" ||
      !Array.isArray(visual.observations) ||
      !visual.observations.length
    ) {
      throw new Error("유효한 VLM 관찰 결과가 없습니다.");
    }

    content.replaceChildren();

    const meta = document.createElement("small");
    meta.textContent =
      `${visual.model} · 실제 VLM · 미검증 관찰`;

    content.append(meta);

    const list = document.createElement("ul");

    visual.observations.forEach((item) => {
      const line = document.createElement("li");

      line.textContent =
        String(item.object_description || "")
          .replace(/^[-*]\\s*/, "");

      list.append(line);
    });

    content.append(list);

    status.textContent = result.cached
      ? "기존 분석 기록"
      : "분석 완료";

    status.dataset.state = "complete";

  } catch (_error) {
    if (state.sessionId !== sessionId) return;

    content.replaceChildren();

    const message = document.createElement("p");
    message.textContent =
      "AI 현장 분석을 완료하지 못했습니다. 직접 수사는 계속할 수 있습니다.";

    content.append(message);

    status.textContent = "분석 보류";
    status.dataset.state = "error";
    retry.hidden = false;

  } finally {
    sceneObservationBusy = false;
    panel.removeAttribute("aria-busy");
    updateReportReadiness();
  }
}

byId("scene-observation-retry").addEventListener(
  "click",
  loadSceneObservation
);




function updateReportReadiness() {

  const button = byId("solve-form").querySelector(
    'button[type="submit"]'
  );

  const status = byId("report-readiness");

  const fields = [
    ["reasoning-input", "추리 과정"],
    ["contradiction-input", "모순 분석"],
    ["alternative-input", "대안 가설 분석"],
  ];

  const shortFields = [];

  fields.forEach(([id, label]) => {
    const length = Array.from(
      byId(id).value.trim()
    ).length;

    const counter = byId(`${id}-count`);

    counter.textContent = `${length}자 / 최소 20자`;
    counter.dataset.valid = String(length >= 20);

    if (length < 20) shortFields.push(label);
  });

  if (state.reportCompleted) {

    button.disabled = true;
    button.textContent = "최종 제출 완료";

    status.textContent =
      "수사가 종료되었습니다. 새 게임에서 다시 도전할 수 있습니다.";

    status.dataset.ready = "false";

    byId("chat-form").querySelector(
      'button[type="submit"]'
    ).disabled = true;

    byId("chat-input").disabled = true;
    byId("chat-target").disabled = true;
    byId("scene-observation-retry").hidden = true;

    return false;
  }

  const missing = [];

  if (!state.initialized) {
    missing.push("게임 초기화");
  }

  if (
    state.progress.total <= 0 ||
    state.progress.found < state.progress.total
  ) {
    missing.push(
      `증거 확보 ${state.progress.found}/${state.progress.total}`
    );
  }

  const selectedEvidence = new Set(
    [...document.querySelectorAll(
      'input[name="evidence"]:checked'
    )].map((item) => item.value)
  );

  if (
    state.evidence.length !== state.progress.total ||
    selectedEvidence.size !== state.progress.total ||
    state.evidence.some(
      (item) => !selectedEvidence.has(item.id)
    )
  ) {
    missing.push("발견한 모든 증거 인용");
  }

  if (!byId("culprit-select").value) {
    missing.push("용의자 지목");
  }

  if (shortFields.length) {
    missing.push(
      `${shortFields.join(", ")} 각각 20자 이상`
    );
  }

  const relationPairs = new Set();

  for (const index of [1, 2]) {

    const suspect = byId(
      `contradiction-suspect-${index}`
    ).value;

    const evidence = byId(
      `contradiction-evidence-${index}`
    ).value;

    if (Boolean(suspect) !== Boolean(evidence)) {
      missing.push("모순 관계 선택을 완성하거나 비우기");
      continue;
    }

    if (suspect && evidence) {

      const pair = `${suspect}:${evidence}`;

      if (relationPairs.has(pair)) {
        missing.push("중복 모순 관계 제거");
      }

      if (!selectedEvidence.has(evidence)) {
        missing.push("모순 관계의 증거 인용");
      }

      relationPairs.add(pair);
    }
  }

  const busy = (
    state.busy.report ||
    state.busy.chat ||
    state.busy.inspection ||
    state.agentLoading ||
    sceneObservationBusy
  );

  const ready = missing.length === 0 && !busy;

  button.disabled = !ready;

  button.textContent = state.busy.report
    ? "보고서 제출 및 AI 분석 중…"
    : "최종 수사 보고서 제출";

  status.dataset.ready = String(ready);

  status.textContent = ready
    ? "제출 준비 완료 · 유효한 최종 제출 기회 1회"
    : busy
      ? "현재 작업이 끝나면 제출 조건을 다시 확인합니다."
      : `남은 조건: ${missing.join(" · ")}`;

  return ready;
}


byId("new-game-button").addEventListener("click", () => {

  if (
    state.busy.report ||
    state.busy.chat ||
    state.busy.inspection ||
    sceneObservationBusy
  ) {
    window.alert(
      "현재 진행 중인 AI 작업이 끝난 뒤 새 게임을 시작해 주세요."
    );
    return;
  }

  if (!window.confirm(
    "새 게임을 시작하시겠습니까? 현재 서버 조사 기록은 삭제되지 않지만 새 세션에서 수사를 시작합니다."
  )) return;

  if (state.caseData) {
    sessionStorage.removeItem(
      sessionStorageKey(state.caseData.id)
    );
  }

  window.location.reload();
});


bootstrap();


/* Final AI response presentation */

function buildChatTechnicalInfo(result, target) {
  const info = [
    `응답 방식: ${result.mode || "unknown"}`,
    `Provider: ${result.provider || "unknown"}`,
    `Model: ${result.model || "unknown"}`,
  ];

  if (Number.isFinite(result.latency_ms)) {
    info.push(`모델 응답 시간: ${result.latency_ms}ms`);
  }

  if (result.mode === "fallback") {
    info.push("검증 후 대체 답변");
  }

  if (
    target === "suspect" &&
    result.mode === "generative" &&
    result.provider === "local_qwen_lora"
  ) {
    info.push("Persona LoRA 적용 모델");
  }

  if (result.diagnostics?.grounding_mode) {
    info.push(
      `Grounding: ${result.diagnostics.grounding_mode}`
    );
  }

  if (result.diagnostics?.visual_observation_count) {
    info.push(
      `VLM 관찰 기록: ${result.diagnostics.visual_observation_count}개`
    );
  }

  return info.join(" · ");
}


function renderChatVisualObservation(result) {
  const records =
    result.diagnostics?.visual_observations || [];

  if (!Array.isArray(records) || !records.length) return;

  const accepted = records.filter((item) =>
    item.verification_status === "unverified" &&
    item.verified_evidence === false &&
    item.can_unlock_evidence === false &&
    item.can_affect_verdict === false &&
    typeof item.text === "string"
  );

  if (!accepted.length) return;

  const card = document.createElement("section");
  card.className = "chat-visual-card";

  const title = document.createElement("h4");
  title.textContent = "AI 이미지 관찰 · 미검증";
  card.append(title);

  accepted.forEach((item) => {
    const label = document.createElement("strong");
    label.textContent = item.scope === "scene"
      ? "전체 현장 이미지"
      : "발견한 증거 이미지";

    const content = document.createElement("p");
    content.textContent = item.text;

    card.append(label, content);
  });

  const notice = document.createElement("small");
  notice.textContent =
    "Qwen3-VL의 관찰 기록입니다. 실제 이미지와 다를 수 있으며 증거 해금이나 사건 판정에는 사용되지 않습니다.";

  card.append(notice);

  const log = byId("chat-log");
  log.append(card);
  log.scrollTop = log.scrollHeight;
}
