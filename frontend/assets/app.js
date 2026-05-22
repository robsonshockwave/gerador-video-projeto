const nicheOptions = ["finanças", "saúde", "tecnologia", "culinária", "educação", "lifestyle", "negócios"];

async function api(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(data.detail || "Falha na requisição");
  }
  return response.json();
}

function projectIdFromPath() {
  const parts = window.location.pathname.split("/").filter(Boolean);
  return parts[1];
}

function formatDate(dateStr) {
  const date = new Date(String(dateStr).replace(" ", "T"));
  if (Number.isNaN(date.getTime())) return dateStr;
  return date.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatSeconds(total) {
  const value = Math.max(0, Math.round(Number(total || 0)));
  const min = Math.floor(value / 60);
  const sec = value % 60;
  return `${String(min).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
}

function compact(number) {
  return new Intl.NumberFormat("pt-BR", { notation: "compact" }).format(Number(number || 0));
}

window.dashboardPage = () => ({
  projects: [],
  creating: false,
  nicheOptions,
  form: { name: "", niche: nicheOptions[0], audience: "" },
  apis: [],
  async init() {
    await Promise.all([this.loadProjects(), this.loadApiStatus()]);
  },
  async loadProjects() {
    this.projects = await api("/api/projects");
  },
  async loadApiStatus() {
    const data = await api("/api/status/apis");
    this.apis = [
      { key: "youtube", label: "YouTube", ok: data.youtube },
      { key: "anthropic", label: "Anthropic", ok: data.anthropic },
      { key: "google_tts", label: "Google TTS", ok: data.google_tts },
      { key: "pexels", label: "Pexels", ok: data.pexels },
      { key: "pixabay", label: "Pixabay", ok: data.pixabay },
    ];
  },
  formatDate,
  downloadUrl(project) {
    return project.render?.output_video ? `/${project.render.output_video.replace(/^\/+/, "")}` : "#";
  },
  openProject(project) {
    const next = project.render?.output_video
      ? `/render/${project.id}`
      : project.media_config
        ? `/preview/${project.id}`
        : project.script
          ? `/midia/${project.id}`
          : project.trends
            ? `/roteiro/${project.id}`
            : `/tendencias/${project.id}`;
    window.location.href = next;
  },
  async createProjectAndGo() {
    this.creating = true;
    try {
      const project = await api("/api/projects", { method: "POST", body: JSON.stringify(this.form) });
      window.location.href = `/tendencias/${project.id}`;
    } finally {
      this.creating = false;
    }
  },
  async deleteProject(id) {
    if (!confirm("Excluir este projeto?")) return;
    await api(`/api/projects/${id}`, { method: "DELETE" });
    this.loadProjects();
  },
});

window.trendsPage = () => ({
  projectId: projectIdFromPath(),
  project: null,
  trends: null,
  loading: false,
  compact,
  async init() {
    this.project = await api(`/api/projects/${this.projectId}`);
    this.trends = this.project.trends;
    if (!this.trends) await this.fetchTrends();
  },
  async fetchTrends() {
    this.loading = true;
    try {
      this.trends = await api(`/api/projects/${this.projectId}/trends`, { method: "POST" });
    } finally {
      this.loading = false;
    }
  },
  goNext() {
    window.location.href = `/roteiro/${this.projectId}`;
  },
});

window.scriptPage = () => ({
  projectId: projectIdFromPath(),
  project: null,
  script: { sections: [], history: [] },
  options: { target_minutes: 5, tone: "educativo", opening_style: "pergunta provocativa" },
  tones: ["educativo", "inspiracional", "polêmico", "prático", "storytelling"],
  openingStyles: ["pergunta provocativa", "afirmação surpreendente", "promessa direta", "história"],
  assistantInstruction: "",
  generating: false,
  wordCount: 0,
  totalSeconds: 0,
  quality: { hook: "Aguardando", cta: "Aguardando", loops: "Aguardando" },
  socket: null,
  async init() {
    this.project = await api(`/api/projects/${this.projectId}`);
    if (this.project.script) {
      this.script = this.project.script;
      this.options = this.script.settings || this.options;
      this.refreshMetrics();
    }
    this.connectSocket();
  },
  connectSocket() {
    this.socket = new WebSocket(`ws://${window.location.host}/ws/project:${this.projectId}`);
    this.socket.onopen = () => this.socket.send("ready");
    this.socket.onmessage = (event) => {
      const payload = JSON.parse(event.data);
      if (payload.event === "script_section") {
        const exists = this.script.sections.find((section) => section.id === payload.section.id);
        if (!exists) this.script.sections.push(payload.section);
        this.refreshMetrics();
      }
    };
  },
  refreshMetrics() {
    const text = (this.script.sections || []).map((section) => section.text || "").join(" ");
    this.wordCount = text.trim() ? text.trim().split(/\s+/).length : 0;
    this.totalSeconds = (this.script.sections || []).reduce((sum, section) => sum + Number(section.estimated_seconds || 0), 0);
    const flags = this.script.sections.flatMap((section) => section.retention_flags || []);
    this.quality = {
      hook: flags.includes("hook") ? "Sim, ja existe uma abertura forte" : "Ainda fraco",
      cta: flags.includes("cta") ? "Sim, CTA identificado" : "Nao encontrado",
      loops: flags.includes("open_loop") ? "Sim, com curiosidade distribuida" : "Ainda pode melhorar",
    };
  },
  formatSeconds,
  async generateScript() {
    this.generating = true;
    this.script.sections = [];
    try {
      this.script = await api(`/api/projects/${this.projectId}/script/generate`, {
        method: "POST",
        body: JSON.stringify(this.options),
      });
      this.refreshMetrics();
    } finally {
      this.generating = false;
    }
  },
  async saveScript() {
    this.script = await api(`/api/projects/${this.projectId}/script/save`, {
      method: "POST",
      body: JSON.stringify({
        sections: this.script.sections,
        settings: this.options,
        history: this.script.history || [],
      }),
    });
    this.refreshMetrics();
  },
  async regenerateSection(section) {
    const instruction = prompt(`Como voce quer ajustar "${section.title}"?`, "Deixe mais direto e forte");
    if (!instruction) return;
    const result = await api(`/api/projects/${this.projectId}/script/improve`, {
      method: "POST",
      body: JSON.stringify({ section_id: section.id, instruction }),
    });
    Object.assign(section, result.section);
    this.script.history = result.history;
    this.refreshMetrics();
  },
  async applyAssistant() {
    if (!this.assistantInstruction || !this.script.sections.length) return;
    const target = this.script.sections[0];
    const result = await api(`/api/projects/${this.projectId}/script/improve`, {
      method: "POST",
      body: JSON.stringify({ section_id: target.id, instruction: this.assistantInstruction }),
    });
    Object.assign(target, result.section);
    this.script.history = result.history;
    this.assistantInstruction = "";
    this.refreshMetrics();
  },
});

window.mediaPage = () => ({
  projectId: projectIdFromPath(),
  project: null,
  activeTab: "voz",
  tabs: [
    { id: "voz", label: "Voz" },
    { id: "imagens", label: "Imagens e clipes" },
    { id: "musica", label: "Música" },
  ],
  media: { voice: { gender: "feminina", speed: 1 }, scenes: [], music_options: [], music_volume: 15 },
  voicePreviewUrl: "",
  async init() {
    this.project = await api(`/api/projects/${this.projectId}`);
    this.media = await api(`/api/projects/${this.projectId}/media`);
    this.media.voice = { gender: this.media.voice?.gender || "feminina", speed: this.media.voice?.speed || 1 };
  },
  async previewVoice() {
    const data = await api(`/api/projects/${this.projectId}/media/voice-preview`, {
      method: "POST",
      body: JSON.stringify(this.media.voice),
    });
    this.voicePreviewUrl = data.url;
  },
  async saveAll() {
    await api(`/api/projects/${this.projectId}/media/save`, {
      method: "POST",
      body: JSON.stringify(this.media),
    });
    window.location.href = `/preview/${this.projectId}`;
  },
});

window.previewPage = () => ({
  projectId: projectIdFromPath(),
  project: null,
  script: { sections: [] },
  media: { scenes: [] },
  selectedScene: null,
  currentScene: null,
  currentCaption: "",
  currentTime: 0,
  duration: 0,
  playing: false,
  volume: 0.8,
  timer: null,
  async init() {
    const data = await api(`/api/projects/${this.projectId}/preview-data`);
    this.project = data.project;
    this.script = data.script;
    this.media = data.media;
    this.media.scenes = this.media.scenes.map((scene, index) => ({ ...scene, order: index }));
    this.duration = this.script.sections.reduce((sum, section) => sum + Number(section.estimated_seconds || 0), 0);
    this.currentScene = this.media.scenes[0];
    this.selectedScene = this.media.scenes[0];
    this.currentCaption = this.currentScene?.text || "";
    this.$nextTick(() => this.enableSorting());
  },
  enableSorting() {
    const el = document.getElementById("timeline");
    if (!el || !window.Sortable) return;
    window.Sortable.create(el, {
      animation: 150,
      onEnd: (evt) => {
        const moved = this.media.scenes.splice(evt.oldIndex, 1)[0];
        this.media.scenes.splice(evt.newIndex, 0, moved);
      },
    });
  },
  togglePlay() {
    this.playing = !this.playing;
    clearInterval(this.timer);
    if (this.playing) {
      this.timer = setInterval(() => {
        this.currentTime += 1;
        if (this.currentTime >= this.duration) {
          this.currentTime = 0;
          this.playing = false;
          clearInterval(this.timer);
        }
        this.updateSceneByTime();
      }, 1000);
    }
  },
  seek() {
    this.updateSceneByTime();
  },
  updateSceneByTime() {
    let cursor = 0;
    for (let i = 0; i < this.script.sections.length; i += 1) {
      const section = this.script.sections[i];
      const next = cursor + Number(section.estimated_seconds || 0);
      if (this.currentTime >= cursor && this.currentTime < next) {
        this.currentScene = this.media.scenes[i];
        this.currentCaption = section.text;
        break;
      }
      cursor = next;
    }
  },
  selectScene(scene) {
    this.selectedScene = scene;
    this.currentScene = scene;
    this.currentCaption = scene.text;
  },
  insertScene() {
    this.media.scenes.push({
      scene_id: `scene-extra-${Date.now()}`,
      title: "Nova cena",
      text: "Nova cena inserida manualmente.",
      visual_keywords: ["nova", "cena"],
      options: this.selectedScene?.options || [],
      selected_media: this.selectedScene?.selected_media || null,
      approved: true,
    });
  },
  removeScene(sceneId) {
    this.media.scenes = this.media.scenes.filter((scene) => scene.scene_id !== sceneId);
    this.selectedScene = this.media.scenes[0] || null;
    this.currentScene = this.media.scenes[0] || null;
  },
  cycleSceneMedia() {
    if (!this.selectedScene?.options?.length) return;
    const idx = this.selectedScene.options.findIndex((option) => option.thumbnail === this.selectedScene.selected_media?.thumbnail);
    this.selectedScene.selected_media = this.selectedScene.options[(idx + 1) % this.selectedScene.options.length];
    this.currentScene = this.selectedScene;
  },
  formatSeconds,
});

window.renderPage = () => ({
  projectId: projectIdFromPath(),
  project: null,
  progress: 0,
  logs: [],
  etaLabel: "Aguardando início",
  socket: null,
  started: false,
  videoUrl: "",
  metadata: {},
  steps: [
    { label: "Gerando áudio da narração", status: "⏳" },
    { label: "Baixando clipes de mídia", status: "⏳" },
    { label: "Montando cenas", status: "⏳" },
    { label: "Adicionando legendas", status: "⏳" },
    { label: "Mixando trilha sonora", status: "⏳" },
    { label: "Exportando vídeo final", status: "⏳" },
  ],
  async init() {
    this.project = await api(`/api/projects/${this.projectId}`);
    const render = await api(`/api/projects/${this.projectId}/render`);
    this.progress = render.progress || 0;
    this.logs = render.logs || [];
    if (render.output_video) this.videoUrl = `/${String(render.output_video).replace(/^\/+/, "")}`;
    if (render.metadata) this.metadata = render.metadata;
    this.connectSocket();
  },
  connectSocket() {
    this.socket = new WebSocket(`ws://${window.location.host}/ws/project:${this.projectId}`);
    this.socket.onopen = () => this.socket.send("ready");
    this.socket.onmessage = (event) => {
      const payload = JSON.parse(event.data);
      if (payload.event === "render_log") {
        this.progress = payload.progress || this.progress;
        this.logs.push(payload.line);
        this.etaLabel = payload.eta_seconds ? `ETA aproximado: ${payload.eta_seconds}s` : "Quase lá";
        this.updateSteps(payload.line);
        this.scrollConsole();
      }
      if (payload.event === "render_complete") {
        this.progress = 100;
        this.videoUrl = payload.output_video;
        this.metadata = payload.metadata || {};
        this.steps.forEach((step) => { step.status = "✅"; });
        this.started = false;
      }
      if (payload.event === "render_error") {
        this.logs.push(`Erro: ${payload.message}`);
        this.started = false;
      }
    };
  },
  updateSteps(line) {
    const mapping = [
      "audio",
      "clipes",
      "cenas",
      "legendas",
      "trilha",
      "video final",
    ];
    this.steps.forEach((step, index) => {
      if (line.toLowerCase().includes(mapping[index])) step.status = "✅";
      if (index > 0 && this.steps[index - 1].status === "✅" && step.status !== "✅") step.status = "⏳";
    });
  },
  scrollConsole() {
    this.$nextTick(() => {
      const consoleBox = document.getElementById("console");
      if (consoleBox) consoleBox.scrollTop = consoleBox.scrollHeight;
    });
  },
  async startRender() {
    this.started = true;
    this.logs = [];
    await api(`/api/projects/${this.projectId}/render/start`, { method: "POST" });
  },
  async copyMetadata() {
    const text = [
      this.metadata.title || "",
      "",
      this.metadata.description || "",
      "",
      (this.metadata.tags || []).join(", "),
    ].join("\n");
    await navigator.clipboard.writeText(text);
  },
});
