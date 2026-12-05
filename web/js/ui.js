/* ORPHÉE — primitives d'interface : échappement, formatage, anneau, toasts, modale. */
"use strict";

const UI = (() => {
  const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (c) => ESC[c]);
  }

  function fmtDate(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return esc(iso);
    return d.toLocaleString("fr-FR", {
      day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
    });
  }

  function fmtDay(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return esc(iso);
    return d.toLocaleDateString("fr-FR", { day: "2-digit", month: "long", year: "numeric" });
  }

  function short(hash, n = 12) {
    if (!hash) return "—";
    const s = String(hash);
    return s.length <= n ? s : s.slice(0, n) + "…";
  }

  function initials(name) {
    const parts = String(name || "?").trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return "?";
    return (parts[0][0] + (parts[1] ? parts[1][0] : "")).toUpperCase();
  }

  const STATUS = {
    sealed: { label: "Scellée", cls: "sealed" },
    open: { label: "Ouverte", cls: "open" },
    closed: { label: "Effacée", cls: "closed" },
    cancelled: { label: "Annulée", cls: "cancelled" },
    draft: { label: "Brouillon", cls: "draft" },
  };

  function statusMeta(status, cancelled) {
    if (cancelled) return STATUS.cancelled;
    return STATUS[status] || STATUS.draft;
  }

  function badge(status, cancelled) {
    const m = statusMeta(status, cancelled);
    return `<span class="badge badge-${m.cls}">${m.label}</span>`;
  }

  function ring(left, total, size = 140, stroke = 10) {
    const safeTotal = Math.max(1, Number(total) || 0);
    const safeLeft = Math.max(0, Math.min(safeTotal, Number(left) || 0));
    const r = (size - stroke) / 2;
    const c = 2 * Math.PI * r;
    const pct = safeLeft / safeTotal;
    const dash = c * pct;
    const tone = pct === 0 ? "var(--danger)" : pct < 0.25 ? "var(--amber)" : "var(--gold)";
    return `<svg class="ring" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" role="img"
      aria-label="${safeLeft} questions restantes sur ${safeTotal}">
      <circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none"
        stroke="rgba(255,255,255,.08)" stroke-width="${stroke}"/>
      <circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none"
        stroke="${tone}" stroke-width="${stroke}" stroke-linecap="round"
        stroke-dasharray="${dash} ${c}"
        transform="rotate(-90 ${size / 2} ${size / 2})"
        style="transition: stroke-dasharray .7s ease, stroke .3s ease"/>
      <text x="50%" y="47%" text-anchor="middle" dominant-baseline="middle" class="ring-num">${safeLeft}</text>
      <text x="50%" y="61%" text-anchor="middle" dominant-baseline="middle" class="ring-cap">sur ${safeTotal}</text>
    </svg>`;
  }

  function toast(message, kind = "info") {
    const root = document.getElementById("toasts");
    if (!root) return;
    const el = document.createElement("div");
    el.className = "toast toast-" + kind;
    el.innerHTML = `<span class="toast-dot"></span><span>${esc(message)}</span>`;
    root.appendChild(el);
    requestAnimationFrame(() => el.classList.add("in"));
    setTimeout(() => {
      el.classList.remove("in");
      setTimeout(() => el.remove(), 280);
    }, 4400);
  }

  let lastFocus = null;

  function modal({ title, body, actions = [], wide = false, onClose = null }) {
    const root = document.getElementById("modal-root");
    if (!root) return;
    lastFocus = document.activeElement;
    root.innerHTML = `
      <div class="modal-backdrop" data-modal-backdrop="1">
        <div class="modal ${wide ? "modal-wide" : ""}" role="dialog" aria-modal="true" aria-label="${esc(title)}">
          <div class="modal-head">
            <h3>${esc(title)}</h3>
            <button class="icon-btn" data-modal-close="1" aria-label="Fermer">×</button>
          </div>
          <div class="modal-body">${body}</div>
          <div class="modal-actions"></div>
        </div>
      </div>`;

    const actionsEl = root.querySelector(".modal-actions");
    actions.forEach((a) => {
      const b = document.createElement("button");
      b.className = "btn " + (a.kind || "btn-ghost");
      b.textContent = a.label;
      b.addEventListener("click", () => a.onClick && a.onClick());
      actionsEl.appendChild(b);
    });

    root.querySelectorAll("[data-modal-close]").forEach((el) => {
      el.addEventListener("click", () => closeModal());
    });
    const backdrop = root.querySelector("[data-modal-backdrop]");
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) closeModal();
    });

    document.addEventListener("keydown", escClose);
    const first = root.querySelector("input, textarea, button.btn");
    if (first) setTimeout(() => first.focus(), 30);
    root._onClose = onClose;
  }

  function escClose(e) {
    if (e.key === "Escape") closeModal();
  }

  function closeModal() {
    const root = document.getElementById("modal-root");
    if (!root) return;
    if (root._onClose) { try { root._onClose(); } catch (_) {} root._onClose = null; }
    root.innerHTML = "";
    document.removeEventListener("keydown", escClose);
    if (lastFocus && lastFocus.focus) { try { lastFocus.focus(); } catch (_) {} }
  }

  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text);
      toast("Copié dans le presse-papiers.", "success");
    } catch (_) {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand("copy"); toast("Copié.", "success"); }
      catch (e) { toast("Copie impossible.", "error"); }
      ta.remove();
    }
  }

  return { esc, fmtDate, fmtDay, short, initials, badge, statusMeta, ring, toast, modal, closeModal, copy };
})();
