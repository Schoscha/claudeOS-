/* Claude OS V2 — Interaktives Excalidraw-kompatibles Whiteboard (Editorial Gold)
 * - 100% lokal im Tailnet (keine CDN-Abhängigkeit)
 * - Speichert & liest Excalidraw-JSON (/api/projects/<slug>/board)
 * - Sascha zeichnet/verschiebt/beschriftet; Claude, Gpee & Antigravity lesen & ergänzen Elemente
 */
(function () {
  class EditorialWhiteboard {
    constructor(canvasId, opts) {
      this.canvas = document.getElementById(canvasId);
      this.ctx = this.canvas ? this.canvas.getContext("2d") : null;
      this.onSave = (opts && opts.onSave) || function () {};
      this.tool = "rectangle";
      this.color = "#d4af37";
      this.elements = [];
      this.undoStack = [];
      this.drawing = false;
      this.draggingIdx = -1;
      this.dragOffset = { x: 0, y: 0 };
      this.currentEl = null;
      this.selectedId = null;
      if (this.canvas) this._bind();
    }

    setTool(t) {
      this.tool = t;
      document.querySelectorAll(".wb-tool").forEach(b => b.classList.toggle("active", b.dataset.tool === t));
    }

    setColor(c) {
      this.color = c;
      document.querySelectorAll(".wb-color").forEach(b => b.classList.toggle("active", b.dataset.color === c));
    }

    load(board) {
      this.elements = Array.isArray(board && board.elements) ? JSON.parse(JSON.stringify(board.elements)) : [];
      this.selectedId = null;
      this.render();
    }

    _pushUndo() {
      this.undoStack.push(JSON.stringify(this.elements));
      if (this.undoStack.length > 25) this.undoStack.shift();
    }

    undo() {
      if (!this.undoStack.length) return;
      this.elements = JSON.parse(this.undoStack.pop());
      this.render();
      this.onSave(this.elements);
    }

    deleteSelected() {
      if (!this.selectedId) return;
      this._pushUndo();
      this.elements = this.elements.filter(e => e.id !== this.selectedId);
      this.selectedId = null;
      this.render();
      this.onSave(this.elements);
    }

    clearAll() {
      if (!this.elements.length) return;
      this._pushUndo();
      this.elements = [];
      this.selectedId = null;
      this.render();
      this.onSave(this.elements);
    }

    exportJson() {
      const data = {
        type: "excalidraw",
        version: 2,
        source: "claude-os-editorial-gold",
        elements: this.elements,
        appState: { viewBackgroundColor: "#141920" }
      };
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "claude-os-board.excalidraw";
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    _pos(ev) {
      const r = this.canvas.getBoundingClientRect();
      const sx = this.canvas.width / r.width;
      const sy = this.canvas.height / r.height;
      const pt = ev.touches ? ev.touches[0] : ev;
      return { x: Math.round((pt.clientX - r.left) * sx), y: Math.round((pt.clientY - r.top) * sy) };
    }

    _hitTest(x, y) {
      for (let i = this.elements.length - 1; i >= 0; i--) {
        const e = this.elements[i];
        const w = Math.abs(e.width || 120);
        const h = Math.abs(e.height || 40);
        const ex = (e.width || 0) < 0 ? e.x + e.width : e.x;
        const ey = (e.height || 0) < 0 ? e.y + e.height : e.y;
        if (x >= ex - 8 && x <= ex + w + 8 && y >= ey - 8 && y <= ey + h + 8) return i;
      }
      return -1;
    }

    _bind() {
      const start = (ev) => {
        const { x, y } = this._pos(ev);
        if (this.tool === "select") {
          const idx = this._hitTest(x, y);
          if (idx >= 0) {
            this.selectedId = this.elements[idx].id;
            this.draggingIdx = idx;
            this.dragOffset = { x: x - this.elements[idx].x, y: y - this.elements[idx].y };
            this._pushUndo();
          } else {
            this.selectedId = null;
          }
          this.render();
          return;
        }
        if (this.tool === "text") {
          const txt = prompt("Beschriftung / Notiz eingeben:");
          if (txt && txt.trim()) {
            this._pushUndo();
            this.elements.push({
              id: "u-" + Math.random().toString(36).slice(2, 9),
              type: "text",
              x, y,
              width: Math.max(110, txt.trim().length * 9),
              height: 30,
              text: txt.trim(),
              strokeColor: this.color,
              textColor: "#f4efe6",
              author: "sascha"
            });
            this.render();
            this.onSave(this.elements);
          }
          return;
        }
        this._pushUndo();
        this.drawing = true;
        this.currentEl = {
          id: "u-" + Math.random().toString(36).slice(2, 9),
          type: this.tool,
          x, y,
          width: 0,
          height: 0,
          points: this.tool === "freedraw" ? [[0, 0]] : undefined,
          strokeColor: this.color,
          backgroundColor: this.tool === "rectangle" || this.tool === "ellipse" ? "rgba(26,32,40,0.86)" : "transparent",
          textColor: "#f4efe6",
          text: "",
          author: "sascha"
        };
        this.elements.push(this.currentEl);
        this.selectedId = this.currentEl.id;
        this.render();
      };

      const move = (ev) => {
        if (this.draggingIdx >= 0) {
          const { x, y } = this._pos(ev);
          this.elements[this.draggingIdx].x = x - this.dragOffset.x;
          this.elements[this.draggingIdx].y = y - this.dragOffset.y;
          this.render();
          return;
        }
        if (!this.drawing || !this.currentEl) return;
        const { x, y } = this._pos(ev);
        if (this.currentEl.type === "freedraw") {
          this.currentEl.points.push([x - this.currentEl.x, y - this.currentEl.y]);
        } else {
          this.currentEl.width = x - this.currentEl.x;
          this.currentEl.height = y - this.currentEl.y;
        }
        this.render();
      };

      const end = () => {
        if (this.draggingIdx >= 0) {
          this.draggingIdx = -1;
          this.onSave(this.elements);
          return;
        }
        if (!this.drawing) return;
        this.drawing = false;
        if (this.currentEl && (this.currentEl.type === "rectangle" || this.currentEl.type === "ellipse")) {
          if (Math.abs(this.currentEl.width) < 12 && Math.abs(this.currentEl.height) < 12) {
            this.currentEl.width = 160;
            this.currentEl.height = 72;
          }
          if (this.currentEl.width < 0) { this.currentEl.x += this.currentEl.width; this.currentEl.width = -this.currentEl.width; }
          if (this.currentEl.height < 0) { this.currentEl.y += this.currentEl.height; this.currentEl.height = -this.currentEl.height; }
        }
        this.currentEl = null;
        this.render();
        this.onSave(this.elements);
      };

      this.canvas.addEventListener("mousedown", start);
      window.addEventListener("mousemove", move);
      window.addEventListener("mouseup", end);
      this.canvas.addEventListener("dblclick", (ev) => {
        const { x, y } = this._pos(ev);
        const idx = this._hitTest(x, y);
        if (idx >= 0) {
          const cur = this.elements[idx].text || "";
          const next = prompt("Text bearbeiten:", cur);
          if (next !== null) {
            this._pushUndo();
            this.elements[idx].text = next.trim();
            this.render();
            this.onSave(this.elements);
          }
        }
      });
    }

    render() {
      if (!this.ctx) return;
      const ctx = this.ctx;
      const w = this.canvas.width, h = this.canvas.height;
      ctx.clearRect(0, 0, w, h);
      // Subtle Editorial Gold dot grid
      ctx.fillStyle = "#11161d";
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = "rgba(212, 175, 55, 0.14)";
      for (let gx = 20; gx < w; gx += 28) {
        for (let gy = 20; gy < h; gy += 28) {
          ctx.fillRect(gx, gy, 1.4, 1.4);
        }
      }

      for (const e of this.elements) {
        ctx.save();
        ctx.strokeStyle = e.strokeColor || "#d4af37";
        ctx.fillStyle = e.backgroundColor || "rgba(26,32,40,0.88)";
        ctx.lineWidth = e.id === this.selectedId ? 2.6 : 1.8;

        if (e.type === "rectangle") {
          const r = 10;
          const x = e.x, y = e.y, ew = e.width || 160, eh = e.height || 72;
          ctx.beginPath();
          ctx.roundRect(x, y, ew, eh, r);
          ctx.fill();
          ctx.stroke();
          if (e.text) {
            ctx.fillStyle = e.textColor || "#f4efe6";
            ctx.font = "500 13px Inter, sans-serif";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText(e.text.slice(0, 32), x + ew / 2, y + eh / 2);
          }
          if (e.author && e.author !== "sascha") {
            ctx.fillStyle = "#e6c978";
            ctx.font = "600 9.5px JetBrains Mono, monospace";
            ctx.textAlign = "right";
            ctx.fillText(e.author.toUpperCase(), x + ew - 8, y + eh - 7);
          }
        } else if (e.type === "ellipse") {
          const ew = Math.abs(e.width || 120), eh = Math.abs(e.height || 70);
          ctx.beginPath();
          ctx.ellipse(e.x + ew / 2, e.y + eh / 2, ew / 2, eh / 2, 0, 0, Math.PI * 2);
          ctx.fill();
          ctx.stroke();
          if (e.text) {
            ctx.fillStyle = e.textColor || "#f4efe6";
            ctx.font = "500 13px Inter, sans-serif";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText(e.text.slice(0, 26), e.x + ew / 2, e.y + eh / 2);
          }
        } else if (e.type === "arrow") {
          const x1 = e.x, y1 = e.y, x2 = e.x + (e.width || 90), y2 = e.y + (e.height || 0);
          ctx.beginPath();
          ctx.moveTo(x1, y1);
          ctx.lineTo(x2, y2);
          ctx.stroke();
          const ang = Math.atan2(y2 - y1, x2 - x1);
          const hl = 11;
          ctx.beginPath();
          ctx.moveTo(x2, y2);
          ctx.lineTo(x2 - hl * Math.cos(ang - 0.45), y2 - hl * Math.sin(ang - 0.45));
          ctx.moveTo(x2, y2);
          ctx.lineTo(x2 - hl * Math.cos(ang + 0.45), y2 - hl * Math.sin(ang + 0.45));
          ctx.stroke();
        } else if (e.type === "freedraw" && Array.isArray(e.points) && e.points.length > 1) {
          ctx.beginPath();
          ctx.moveTo(e.x + e.points[0][0], e.y + e.points[0][1]);
          for (let i = 1; i < e.points.length; i++) {
            ctx.lineTo(e.x + e.points[i][0], e.y + e.points[i][1]);
          }
          ctx.stroke();
        } else if (e.type === "text") {
          ctx.fillStyle = e.textColor || "#f4efe6";
          ctx.font = "600 14px Inter, sans-serif";
          ctx.fillText(e.text || "", e.x, e.y + 14);
        }
        ctx.restore();
      }
    }
  }

  window.EditorialWhiteboard = EditorialWhiteboard;
})();
