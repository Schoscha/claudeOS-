const { Plugin, ItemView, PluginSettingTab, Setting, Notice, requestUrl } = require("obsidian");

const VIEW_DASHBOARD = "claude-os-dashboard-view";
const VIEW_ORB = "claude-os-orb-view";

const DEFAULT_SETTINGS = {
  apiBase: "http://127.0.0.1:8895/station-api",
  webHudUrl: "https://central.station.sascha-kruss.de/claude-os/",
  liveRingUrl: "http://100.71.9.93:8894/",
  defaultAgent: "fcc-claude",
  morningReportPath: "10-wissen/gedaechtnis/MORGEN-BERICHT.md",
  auftraegePrefix: "20-projekte/auftraege/"
};

function drawOrbLoop(canvas, getMode, getState) {
  const ctx = canvas.getContext("2d");
  const N = 120;
  const pts = Array.from({ length: N }, (_, i) => ({
    phi: Math.acos(1 - (2 * (i + 0.5)) / N),
    theta: Math.PI * (1 + Math.sqrt(5)) * i
  }));
  let t = 0;
  let stopped = false;

  function frame() {
    if (stopped) return;
    const st = getState();
    t += st === "listening" ? 0.032 : st === "working" ? 0.025 : 0.012;
    const w = canvas.width, h = canvas.height, cx = w / 2, cy = h / 2;
    ctx.clearRect(0, 0, w, h);
    const isCodex = getMode() === "fcc-codex";
    const rgb = isCodex ? "96,165,250" : "56,232,176";
    const r = st === "listening" ? 96 + Math.sin(t * 4) * 8 : 88 + Math.sin(t * 2) * 3;

    const grad = ctx.createRadialGradient(cx, cy, 8, cx, cy, r + 28);
    grad.addColorStop(0, `rgba(${rgb},0.32)`);
    grad.addColorStop(0.65, `rgba(${rgb},0.08)`);
    grad.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(cx, cy, r + 28, 0, Math.PI * 2);
    ctx.fill();

    for (const p of pts) {
      const x0 = Math.sin(p.phi) * Math.cos(p.theta + t);
      const y0 = Math.cos(p.phi);
      const z0 = Math.sin(p.phi) * Math.sin(p.theta + t);
      const y1 = y0 * Math.cos(t * 0.4) - z0 * Math.sin(t * 0.4);
      const z1 = y0 * Math.sin(t * 0.4) + z0 * Math.cos(t * 0.4);
      const scale = 220 / (220 + z1 * r);
      const x = cx + x0 * r * scale;
      const y = cy + y1 * r * scale;
      const alpha = Math.max(0.18, (z1 + 1.2) / 2.2);
      ctx.fillStyle = `rgba(${rgb},${alpha.toFixed(2)})`;
      ctx.beginPath();
      ctx.arc(x, y, 2.0 * scale, 0, Math.PI * 2);
      ctx.fill();
    }
    requestAnimationFrame(frame);
  }
  frame();
  return () => { stopped = true; };
}

class ClaudeOsDashboardView extends ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    this.plugin = plugin;
  }
  getViewType() { return VIEW_DASHBOARD; }
  getDisplayText() { return "Claude OS Dashboard"; }
  getIcon() { return "cpu"; }

  async onOpen() {
    await this.render();
  }

  async render() {
    const root = this.containerEl.children[1];
    root.empty();
    const isCodex = this.plugin.currentAgent === "fcc-codex";
    const wrap = root.createDiv({ cls: "cos-wrap" + (isCodex ? " cos-codex" : "") });

    // Header
    const hd = wrap.createDiv({ cls: "cos-header" });
    const title = hd.createDiv({ cls: "cos-title" });
    title.createSpan({ cls: "cos-dot" });
    title.createSpan({ text: "CLAUDE OS · OBSIDIAN HUD (CENTRAL LIVE)" });

    const ctrls = hd.createDiv({ cls: "cos-controls" });
    const toggle = ctrls.createDiv({ cls: "cos-toggle" });
    const btnC = toggle.createEl("button", { text: "Claude Code", cls: !isCodex ? "is-active" : "" });
    const btnX = toggle.createEl("button", { text: "</> Codex", cls: isCodex ? "is-active" : "" });
    btnC.onclick = () => this.plugin.setAgent("fcc-claude");
    btnX.onclick = () => this.plugin.setAgent("fcc-codex");

    const apiBadge = ctrls.createSpan({ cls: "cos-badge", text: "Verbinde…" });
    const btnRefresh = ctrls.createEl("button", { text: "↻ Sync" });
    btnRefresh.onclick = () => this.render();
    const btnWeb = ctrls.createEl("button", { text: "↗ Web-HUD" });
    btnWeb.onclick = () => window.open(this.plugin.settings.webHudUrl, "_blank");

    // Fetch Central API + Local Vault in parallel
    const [cockpit, usage, heute, knoepfe, plaene, aktivitaet, morningInfo, localPlans] = await Promise.all([
      this.plugin.apiGet("/cockpit"),
      this.plugin.apiGet("/modelle/verbrauch"),
      this.plugin.apiGet("/heute/liste"),
      this.plugin.apiGet("/knoepfe"),
      this.plugin.apiGet("/plan/liste"),
      this.plugin.apiGet("/aktivitaet"),
      this.plugin.readMorningReport(),
      this.plugin.readLocalPlans()
    ]);

    const centralOnline = Boolean(cockpit && cockpit.ok);
    apiBadge.setText(centralOnline ? "● CENTRAL LIVE" : "○ VAULT ONLY (Tunnel aus)");
    apiBadge.addClass(centralOnline ? "ok" : "warn");

    // Usage Bar
    const usageBox = wrap.createDiv({ cls: "cos-usage" });
    const uTop = usageBox.createDiv({ cls: "cos-usage-top" });
    uTop.createSpan({ text: (isCodex ? "CODEX" : "CLAUDE") + " · CENTRAL API VERBRAUCH (30 TAGE)" });
    const t30 = (usage && usage["30_tage"]) || {};
    const calls = t30.aufrufe || 0;
    const kTok = Math.round(((t30.ein || 0) + (t30.aus || 0)) / 1000);
    uTop.createSpan({ text: centralOnline ? `${calls} Aufrufe · ${kTok}k Tokens` : "Tunnel starten für Live-Werte" });
    const bar = usageBox.createDiv({ cls: "cos-bar" });
    const pct = centralOnline ? Math.min(100, Math.max(8, Math.round(calls / 2))) : 15;
    bar.createDiv({ attr: { style: `width:${pct}%` } });

    // 4 KPI Cards (Video 12:44)
    const kpis = wrap.createDiv({ cls: "cos-kpis" });
    const rechner = (cockpit && cockpit.rechner) || [];
    const vps = rechner.find(r => r.id === "vps") || {};
    const home = rechner.find(r => r.id === "homeserver") || {};
    const amp = (cockpit && cockpit.ampeln) || {};
    const mdCount = this.app.vault.getMarkdownFiles().length;
    const planItems = (plaene && plaene.plaene) || localPlans;

    const cardsData = [
      { l: "VPS RAM", v: vps.ram_prozent != null ? `${vps.ram_prozent}%` : "—", s: vps.platte_prozent != null ? `Platte ${vps.platte_prozent}% · Last ${vps.last}` : "Central-Tunnel benötigt" },
      { l: "HOMESERVER", v: home.ram_prozent != null ? `${home.ram_prozent}%` : "—", s: home.platte_prozent != null ? `Platte ${home.platte_prozent}% · Last ${home.last}` : "Central-Tunnel benötigt" },
      { l: "DIENSTE AMPEL", v: centralOnline ? `🟢${amp.gruen || 0}` : "—", s: centralOnline ? `🟡${amp.gelb || 0} · 🔴${amp.rot || 0} (${cockpit.dienste_gesamt || 0} ges.)` : "Offline-Modus" },
      { l: "SECOND BRAIN", v: `${mdCount}`, s: `Markdown-Notizen · ${planItems.length} Pläne` }
    ];
    for (const c of cardsData) {
      const el = kpis.createDiv({ cls: "cos-kpi" });
      el.createDiv({ cls: "cos-kpi-label", text: c.l });
      el.createDiv({ cls: "cos-kpi-val", text: c.v });
      el.createDiv({ cls: "cos-kpi-sub", text: c.s });
    }

    // Featured Card: Morning Report from Vault
    const feat = wrap.createDiv({ cls: "cos-featured" });
    const fLeft = feat.createDiv();
    fLeft.createDiv({ cls: "cos-kpi-label", text: "MORGEN-BERICHT · SECOND BRAIN" });
    fLeft.createDiv({ cls: "cos-featured-title", text: morningInfo.title });
    fLeft.createDiv({ cls: "cos-featured-sub", text: morningInfo.summary });
    const fBtns = feat.createDiv({ cls: "cos-controls" });
    const btnOpenReport = fBtns.createEl("button", { text: "📄 Notiz öffnen" });
    btnOpenReport.onclick = () => this.plugin.openVaultFile(this.plugin.settings.morningReportPath);
    const btnOrb = fBtns.createEl("button", { text: "◎ Live-Orb öffnen" });
    btnOrb.onclick = () => this.plugin.activateOrbView();

    // Skill / Auftrag Buttons (Video 12:44 — up to 10 clickable buttons)
    const shd = wrap.createDiv({ cls: "cos-section-hd" });
    shd.createSpan({ text: `CENTRAL SKILL- & AUFTRAGS-KNÖPFE (${isCodex ? "CODEX" : "CLAUDE CODE"})` });
    shd.createSpan({ text: centralOnline ? "1 Klick → tmux auf VPS" : "Central-API offline" });

    const skillsGrid = wrap.createDiv({ cls: "cos-skills" });
    const kList = (knoepfe && knoepfe.knoepfe) || [];
    if (kList.length) {
      for (const k of kList.slice(0, 10)) {
        const b = skillsGrid.createEl("button", { cls: "cos-skill-btn" });
        b.createDiv({ cls: "cos-skill-name", text: k.titel || k.id });
        b.createDiv({ cls: "cos-skill-meta", text: `▶ Start mit ${isCodex ? "Codex" : "Claude"}` });
        b.onclick = async () => {
          new Notice(`Starte „${k.titel}“ mit ${this.plugin.currentAgent}…`);
          const res = await this.plugin.apiPost("/knoepfe/ausfuehren", { id: k.id, agent: this.plugin.currentAgent });
          if (res && res.ok) new Notice(`Läuft im Hintergrund (tmux): ${k.titel}`);
          else new Notice("Start fehlgeschlagen (Central-Tunnel prüfen).");
        };
      }
    } else {
      skillsGrid.createDiv({ cls: "cos-kpi-sub", text: "Keine Live-Knöpfe geladen — starte scripts\\start-central-tunnel.ps1 für volle Central-Anbindung." });
    }

    // Bottom 3 Panels: TODAY · TASKS · MORNING INTEL
    const panels = wrap.createDiv({ cls: "cos-panels" });

    // Panel 1: TODAY
    const pToday = panels.createDiv({ cls: "cos-panel" });
    pToday.createDiv({ cls: "cos-kpi-label", text: "HEUTE / TODAY" });
    const hItems = (heute && heute.items) || [];
    if (hItems.length) {
      for (const it of hItems.slice(0, 5)) {
        const row = pToday.createDiv({ cls: "cos-item" });
        row.createDiv({ cls: "cos-item-title", text: it.titel || "Punkt" });
        row.createDiv({ cls: "cos-item-meta", text: (it.detail || "").slice(0, 100) });
      }
    } else {
      pToday.createDiv({ cls: "cos-item-meta", text: centralOnline ? "Keine offenen Punkte." : "Lädt über Central-Tunnel." });
    }

    // Panel 2: TASKS / PLANS
    const pTasks = panels.createDiv({ cls: "cos-panel" });
    pTasks.createDiv({ cls: "cos-kpi-label", text: "AUFTRÄGE / TASKS (VAULT)" });
    if (planItems.length) {
      for (const p of planItems.slice(0, 5)) {
        const row = pTasks.createDiv({ cls: "cos-item" });
        row.createDiv({ cls: "cos-item-title", text: p.titel || p.id });
        row.createDiv({ cls: "cos-item-meta", text: `${p.status || "aktiv"} · ${p.agent || "Vault"}` });
        if (p.path) row.onclick = () => this.plugin.openVaultFile(p.path);
        else if (p.id) row.onclick = () => this.plugin.openVaultFile(`${this.plugin.settings.auftraegePrefix}${p.id}/PLAN.md`);
      }
    } else {
      pTasks.createDiv({ cls: "cos-item-meta", text: "Keine Pläne gefunden." });
    }

    // Panel 3: MORNING INTEL / AI WIRE
    const pWire = panels.createDiv({ cls: "cos-panel" });
    pWire.createDiv({ cls: "cos-kpi-label", text: "MORNING INTEL / AI WIRE" });
    const aItems = (aktivitaet && aktivitaet.eintraege) || [];
    if (aItems.length) {
      for (const a of aItems.slice(0, 6)) {
        const row = pWire.createDiv({ cls: "cos-item" });
        row.createDiv({ cls: "cos-item-title", text: `${a.wer || "Agent"} · ${(a.zeit || "").slice(11, 16)}` });
        row.createDiv({ cls: "cos-item-meta", text: (a.was || "").slice(0, 100) });
      }
    } else {
      pWire.createDiv({ cls: "cos-item-meta", text: "Aktivität lädt über Central-Tunnel (oder Morgen-Bericht oben öffnen)." });
    }
  }
}

class ClaudeOsOrbView extends ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    this.plugin = plugin;
    this.orbState = "idle";
    this.stopAnim = null;
  }
  getViewType() { return VIEW_ORB; }
  getDisplayText() { return "Claude OS Orb"; }
  getIcon() { return "mic"; }

  async onOpen() {
    this.render();
  }
  async onClose() {
    if (this.stopAnim) this.stopAnim();
  }

  render() {
    if (this.stopAnim) this.stopAnim();
    const root = this.containerEl.children[1];
    root.empty();
    const isCodex = this.plugin.currentAgent === "fcc-codex";
    const wrap = root.createDiv({ cls: "cos-orb-wrap" + (isCodex ? " cos-codex" : "") });

    const canvas = wrap.createEl("canvas", { cls: "cos-orb-canvas", attr: { width: "300", height: "300" } });
    this.stopAnim = drawOrbLoop(canvas, () => this.plugin.currentAgent, () => this.orbState);

    wrap.createDiv({ cls: "cos-orb-title", text: isCodex ? "CODEX · LIVE CORE" : "CLAUDE · LIVE CORE" });
    const statusEl = wrap.createDiv({ cls: "cos-orb-status", text: "Klick auf den Orb oder unten tippen" });

    canvas.onclick = () => {
      window.open(this.plugin.settings.liveRingUrl, "_blank");
      statusEl.setText("Live-Ring geöffnet (8894)");
    };

    const inp = wrap.createEl("input", { cls: "cos-orb-input", attr: { placeholder: "An Central-Chat senden…" } });
    inp.addEventListener("keydown", async (e) => {
      if (e.key === "Enter" && inp.value.trim()) {
        const text = inp.value.trim();
        inp.value = "";
        this.orbState = "working";
        statusEl.setText("Sende an Central Claude-Chat…");
        const res = await this.plugin.apiPost("/claude-chat/senden", { text });
        this.orbState = "idle";
        statusEl.setText(res && res.ok ? "Gesendet! Antwort im Web-HUD / Chat." : "Central-Tunnel nicht aktiv.");
      }
    });

    const btns = wrap.createDiv({ cls: "cos-orb-btns" });
    const bDash = btns.createEl("button", { text: "⌘ Dashboard öffnen" });
    bDash.onclick = () => this.plugin.activateDashboardView();
    const bRing = btns.createEl("button", { text: "🎙 Live-Ring starten" });
    bRing.onclick = () => window.open(this.plugin.settings.liveRingUrl, "_blank");
    const bMode = btns.createEl("button", { text: isCodex ? "Wechseln zu Claude Code" : "Wechseln zu Codex" });
    bMode.onclick = () => this.plugin.setAgent(isCodex ? "fcc-claude" : "fcc-codex");
  }
}

class ClaudeOsSettingTab extends PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }
  display() {
    const { containerEl } = this;
    containerEl.empty();
    containerEl.createEl("h2", { text: "Claude OS HUD — Zentrale Anbindung" });

    new Setting(containerEl)
      .setName("Central Station API URL")
      .setDesc("Standard über lokalen SSH-Tunnel: http://127.0.0.1:8895/station-api")
      .addText(t => t.setValue(this.plugin.settings.apiBase).onChange(async v => {
        this.plugin.settings.apiBase = v.trim().replace(/\/$/, "");
        await this.plugin.saveSettings();
      }));

    new Setting(containerEl)
      .setName("Web-HUD URL")
      .setDesc("Deine Standalone-Webseite auf Central Station")
      .addText(t => t.setValue(this.plugin.settings.webHudUrl).onChange(async v => {
        this.plugin.settings.webHudUrl = v.trim();
        await this.plugin.saveSettings();
      }));

    new Setting(containerEl)
      .setName("Live-Ring URL")
      .setDesc("Editorial Gold Live Ring (Standard: http://100.71.9.93:8894/)")
      .addText(t => t.setValue(this.plugin.settings.liveRingUrl).onChange(async v => {
        this.plugin.settings.liveRingUrl = v.trim();
        await this.plugin.saveSettings();
      }));

    new Setting(containerEl)
      .setName("Morgen-Bericht Pfad im Vault")
      .addText(t => t.setValue(this.plugin.settings.morningReportPath).onChange(async v => {
        this.plugin.settings.morningReportPath = v.trim();
        await this.plugin.saveSettings();
      }));
  }
}

module.exports = class ClaudeOsHudPlugin extends Plugin {
  async onload() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS, await this.loadData());
    this.currentAgent = this.settings.defaultAgent || "fcc-claude";

    this.registerView(VIEW_DASHBOARD, leaf => new ClaudeOsDashboardView(leaf, this));
    this.registerView(VIEW_ORB, leaf => new ClaudeOsOrbView(leaf, this));

    this.addRibbonIcon("cpu", "Claude OS Dashboard öffnen", () => {
      this.activateDashboardView();
      this.activateOrbView();
    });

    this.addCommand({
      id: "open-claude-os-dashboard",
      name: "Claude OS: Dashboard öffnen",
      callback: () => this.activateDashboardView()
    });
    this.addCommand({
      id: "open-claude-os-orb",
      name: "Claude OS: Live-Orb in Seitenleiste öffnen",
      callback: () => this.activateOrbView()
    });
    this.addCommand({
      id: "refresh-claude-os",
      name: "Claude OS: Central-Daten neu laden",
      callback: () => this.refreshViews()
    });

    this.addSettingTab(new ClaudeOsSettingTab(this.app, this));
  }

  async saveSettings() {
    await this.saveData(this.settings);
  }

  setAgent(agent) {
    this.currentAgent = agent;
    new Notice("Claude OS Modus: " + (agent === "fcc-codex" ? "Codex" : "Claude Code"));
    this.refreshViews();
  }

  refreshViews() {
    for (const leaf of this.app.workspace.getLeavesOfType(VIEW_DASHBOARD)) {
      if (leaf.view && leaf.view.render) leaf.view.render();
    }
    for (const leaf of this.app.workspace.getLeavesOfType(VIEW_ORB)) {
      if (leaf.view && leaf.view.render) leaf.view.render();
    }
  }

  async activateDashboardView() {
    const existing = this.app.workspace.getLeavesOfType(VIEW_DASHBOARD);
    if (existing.length) {
      this.app.workspace.revealLeaf(existing[0]);
      return;
    }
    const leaf = this.app.workspace.getLeaf(true);
    await leaf.setViewState({ type: VIEW_DASHBOARD, active: true });
    this.app.workspace.revealLeaf(leaf);
  }

  async activateOrbView() {
    const existing = this.app.workspace.getLeavesOfType(VIEW_ORB);
    if (existing.length) {
      this.app.workspace.revealLeaf(existing[0]);
      return;
    }
    const leaf = this.app.workspace.getLeftLeaf(false);
    await leaf.setViewState({ type: VIEW_ORB, active: true });
    this.app.workspace.revealLeaf(leaf);
  }

  async openVaultFile(relPath) {
    const f = this.app.vault.getAbstractFileByPath(relPath);
    if (f) {
      await this.app.workspace.getLeaf(false).openFile(f);
    } else {
      new Notice("Datei im Vault nicht gefunden: " + relPath);
    }
  }

  async readMorningReport() {
    try {
      const f = this.app.vault.getAbstractFileByPath(this.settings.morningReportPath);
      if (!f) return { title: "Kein Morgen-Bericht gefunden", summary: this.settings.morningReportPath };
      const txt = await this.app.vault.read(f);
      const lines = txt.split(/\r?\n/).map(l => l.trim()).filter(Boolean);
      const h1 = lines.find(l => l.startsWith("# ")) || "Morgen-Bericht";
      const bullet = lines.find(l => l.startsWith("- ")) || "Klicke auf „Notiz öffnen“ für Details.";
      return { title: h1.replace(/^#\s+/, ""), summary: bullet.replace(/^-\s+/, "").slice(0, 140) };
    } catch {
      return { title: "Morgen-Bericht", summary: "Konnte nicht gelesen werden." };
    }
  }

  async readLocalPlans() {
    try {
      const files = this.app.vault.getMarkdownFiles()
        .filter(f => f.path.startsWith(this.settings.auftraegePrefix) && f.name === "PLAN.md")
        .sort((a, b) => b.stat.mtime - a.stat.mtime)
        .slice(0, 6);
      const out = [];
      for (const f of files) {
        const txt = await this.app.vault.read(f);
        const titleLine = (txt.match(/^#\s+(.+)$/m) || [])[1] || f.parent.name;
        const statusLine = (txt.match(/^Status:\s*(.+)$/mi) || [])[1] || "aktiv";
        out.push({ id: f.parent.name, titel: titleLine, status: statusLine, path: f.path });
      }
      return out;
    } catch {
      return [];
    }
  }

  async apiGet(ep) {
    try {
      const r = await requestUrl({ url: this.settings.apiBase + ep, method: "GET", throw: false });
      if (r.status >= 200 && r.status < 300) return r.json;
      return null;
    } catch {
      return null;
    }
  }

  async apiPost(ep, body) {
    try {
      const r = await requestUrl({
        url: this.settings.apiBase + ep,
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
        throw: false
      });
      if (r.status >= 200 && r.status < 300) return r.json;
      return null;
    } catch {
      return null;
    }
  }
};
