(function () {
  "use strict";
  const BTN_ID = "claudeOsNavBtn";
  const SEC_ID = "claudeOsAdminSection";
  const TARGETS = [
    { key: "claude", cap: "Claude", title: "Claude-Modus (Claude OS)", placeholder: "z. B. auto oder claude-sonnet-5-5" },
    { key: "codex", cap: "Codex", title: "</> Codex-Modus (Claude OS)", placeholder: "z. B. auto oder gpt-6.1-terra" },
    { key: "antigravity", cap: "Antigravity", title: "Antigravity-Modus (Claude OS)", placeholder: "z. B. gemini-3.8-flash oder auto" }
  ];

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, m => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[m]));
  }

  function buildSection() {
    let sec = document.getElementById(SEC_ID);
    if (sec) return sec;
    const main = document.querySelector("main.main") || document.querySelector("main") || document.body;
    sec = document.createElement("section");
    sec.id = SEC_ID;
    sec.hidden = true;
    sec.style.cssText = "padding: 20px 24px; max-width: 1240px;";

    const cardsHtml = TARGETS.map(t => `
      <article style="border:1px solid rgba(148,163,184,.25);border-radius:12px;padding:16px;background:rgba(15,23,42,.35);display:flex;flex-direction:column;gap:10px;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <h3 style="margin:0;font-size:15px;">${esc(t.title)}</h3>
          <span id="cosBadge${t.cap}" style="font-size:11.5px;opacity:.8;">lädt…</span>
        </div>
        <label style="display:flex;flex-direction:column;gap:4px;font-size:12.5px;">
          Provider
          <select id="cosProv${t.cap}" style="padding:8px;border-radius:8px;"></select>
        </label>
        <label style="display:flex;flex-direction:column;gap:4px;font-size:12.5px;">
          Modell (Live-Liste)
          <select id="cosMod${t.cap}" style="padding:8px;border-radius:8px;"></select>
        </label>
        <label style="display:flex;flex-direction:column;gap:4px;font-size:12.5px;">
          Oder eigenes Modell
          <input id="cosCustom${t.cap}" type="text" placeholder="${esc(t.placeholder)}" style="padding:8px;border-radius:8px;">
        </label>
        <div style="display:flex;gap:8px;margin-top:4px;">
          <button type="button" class="primary-button" id="cosSave${t.cap}">Speichern</button>
          <button type="button" class="secondary-button" id="cosTest${t.cap}">Kurz testen</button>
        </div>
        <div id="cosOut${t.cap}" style="font-size:12px;opacity:.88;min-height:18px;"></div>
      </article>
    `).join("");

    sec.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:18px;">
        <div>
          <h2 style="margin:0 0 4px 0;">Claude OS · Provider &amp; Modelle (Claude · Codex · Antigravity)</h2>
          <p style="margin:0;opacity:.75;font-size:13px;">Wähle hier getrennt für <strong>Claude</strong>, <strong>Codex</strong> und <strong>Antigravity</strong> den aktiven Provider und das Modell. Alle übrigen FCC-Admin-Funktionen bleiben unverändert.</p>
        </div>
        <div style="display:flex;gap:8px;">
          <button type="button" class="secondary-button" id="cosReloadBtn">↻ Neu laden</button>
          <a href="/" class="primary-button" style="text-decoration:none;display:inline-flex;align-items:center;">↗ Claude OS HUD öffnen</a>
        </div>
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;">${cardsHtml}</div>
    `;
    main.appendChild(sec);

    sec.querySelector("#cosReloadBtn").onclick = loadProfiles;
    for (const t of TARGETS) {
      sec.querySelector("#cosProv" + t.cap).onchange = () => refreshModels(t);
      sec.querySelector("#cosMod" + t.cap).onchange = e => { sec.querySelector("#cosCustom" + t.cap).value = e.target.value; };
      sec.querySelector("#cosSave" + t.cap).onclick = () => saveProfile(t);
      sec.querySelector("#cosTest" + t.cap).onclick = () => testProfile(t);
    }
    return sec;
  }

  async function refreshModels(t, selectedModel) {
    try {
      const prov = document.getElementById("cosProv" + t.cap).value;
      const r = await fetch("/api/provider?provider=" + encodeURIComponent(prov));
      if (!r.ok) return;
      const d = await r.json();
      const sel = document.getElementById("cosMod" + t.cap);
      const models = d.models || ["auto"];
      sel.innerHTML = models.map(m => `<option value="${esc(m)}">${esc(m)}</option>`).join("");
      const chosen = selectedModel || models[0] || "auto";
      if (models.includes(chosen)) sel.value = chosen;
      document.getElementById("cosCustom" + t.cap).value = chosen;
    } catch {}
  }

  async function loadProfiles() {
    try {
      const r = await fetch("/api/provider");
      if (!r.ok) return;
      const d = await r.json();
      if (!d.ok) return;
      const provs = d.providers || [];
      const profiles = d.profiles || {};
      for (const t of TARGETS) {
        const selP = document.getElementById("cosProv" + t.cap);
        selP.innerHTML = provs.map(p => `<option value="${esc(p.id)}">${esc(p.name)}</option>`).join("");
        const cur = profiles[t.key] || { provider: "freellmapi", model: "auto" };
        selP.value = cur.provider;
        document.getElementById("cosBadge" + t.cap).textContent = `${cur.provider} · ${cur.model}`;
        await refreshModels(t, cur.model);
      }
    } catch {}
  }

  async function saveProfile(t) {
    const provider = document.getElementById("cosProv" + t.cap).value;
    const model = (document.getElementById("cosCustom" + t.cap).value || document.getElementById("cosMod" + t.cap).value || "auto").trim();
    const out = document.getElementById("cosOut" + t.cap);
    out.textContent = "Speichere…";
    try {
      const r = await fetch("/api/provider", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target: t.key, provider, model })
      });
      const d = await r.json();
      if (r.ok && d.ok) {
        document.getElementById("cosBadge" + t.cap).textContent = `${provider} · ${model}`;
        out.textContent = `Gespeichert: ${provider} (${model})`;
      } else {
        out.textContent = "Fehler beim Speichern.";
      }
    } catch (e) {
      out.textContent = "Fehler: " + e.message;
    }
  }

  async function testProfile(t) {
    const out = document.getElementById("cosOut" + t.cap);
    out.textContent = "Teste Verbindung…";
    try {
      const r = await fetch("/api/jev", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: "Sag in 4 Worten: Test erfolgreich.", agent: t.key })
      });
      const d = await r.json();
      out.textContent = d.ok ? `Antwort (${d.provider || t.key}): ${d.antwort}` : "Fehler: " + (d.fehler || "unbekannt");
    } catch (e) {
      out.textContent = "Fehler: " + e.message;
    }
  }

  function showClaudeOs() {
    const sec = buildSection();
    const main = sec.parentElement;
    Array.from(main.children).forEach(ch => {
      if (ch.id !== SEC_ID) {
        if (!ch.dataset.cosPrevHidden) ch.dataset.cosPrevHidden = ch.hidden ? "1" : "0";
        ch.hidden = true;
      }
    });
    sec.hidden = false;
    const nav = document.getElementById("sectionNav");
    if (nav) {
      nav.querySelectorAll("button, a").forEach(b => {
        b.classList.remove("active", "is-active");
        b.removeAttribute("aria-current");
      });
      const myBtn = document.getElementById(BTN_ID);
      if (myBtn) {
        myBtn.classList.add("active", "is-active");
        myBtn.setAttribute("aria-current", "page");
      }
    }
    loadProfiles();
  }

  function hideClaudeOs() {
    const sec = document.getElementById(SEC_ID);
    if (!sec || sec.hidden) return;
    sec.hidden = true;
    const main = sec.parentElement;
    Array.from(main.children).forEach(ch => {
      if (ch.id !== SEC_ID && ch.dataset.cosPrevHidden !== undefined) {
        ch.hidden = ch.dataset.cosPrevHidden === "1";
        delete ch.dataset.cosPrevHidden;
      }
    });
  }

  function injectNav() {
    const nav = document.getElementById("sectionNav");
    if (!nav || document.getElementById(BTN_ID)) return;
    const sample = nav.querySelector("button");
    const btn = document.createElement("button");
    btn.id = BTN_ID;
    btn.type = "button";
    btn.className = sample ? sample.className.replace(/\b(active|is-active)\b/g, "").trim() : "nav-item";
    btn.textContent = "Claude OS (Claude · Codex · Antigravity)";
    btn.style.marginTop = "6px";
    btn.onclick = (e) => {
      e.preventDefault();
      e.stopPropagation();
      showClaudeOs();
    };
    nav.appendChild(btn);

    nav.addEventListener("click", (e) => {
      const targetBtn = e.target.closest("button, a");
      if (targetBtn && targetBtn.id !== BTN_ID) {
        hideClaudeOs();
      }
    }, true);
    obs.disconnect();
  }

  const obs = new MutationObserver(() => injectNav());
  obs.observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("DOMContentLoaded", injectNav);
  setTimeout(injectNav, 400);
  setTimeout(injectNav, 1200);
})();
