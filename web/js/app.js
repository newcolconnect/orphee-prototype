/* ORPHÉE — application (routing, comptes cabinet, gestion clients, cycle capsule). */
"use strict";

/* ---------- état global ---------- */

const Store = {
  accountsKey: "orphee.accounts",
  wsKey: (email) => "orphee.ws." + email.toLowerCase(),
  session: null,

  accounts() { return JSON.parse(localStorage.getItem(this.accountsKey) || "[]"); },
  saveAccounts(a) { localStorage.setItem(this.accountsKey, JSON.stringify(a)); },

  async createAccount(firm, email, pass) {
    const accounts = this.accounts();
    if (accounts.some(a => a.email === email.toLowerCase())) return false;
    accounts.push({ firm, email: email.toLowerCase(), hash: await ORPHEE.sha256(pass) });
    this.saveAccounts(accounts);
    return true;
  },

  async signIn(email, pass) {
    const hash = await ORPHEE.sha256(pass);
    const acc = this.accounts().find(a => a.email === email.toLowerCase() && a.hash === hash);
    if (!acc) return null;
    this.session = acc;
    return acc;
  },

  loadWorkspace(email) {
    const raw = localStorage.getItem(this.wsKey(email));
    if (raw) return JSON.parse(raw);
    return { firm: this.session ? this.session.firm : "", clients: [] };
  },
  saveWorkspace(email, ws) { localStorage.setItem(this.wsKey(email), JSON.stringify(ws)); },

  async seedDemo() {
    const email = "demo@orphee.demo";
    const accounts = this.accounts();
    if (!accounts.some(a => a.email === email)) {
      accounts.push({ firm: "Holloway & Partners — Estate Law", email, hash: await ORPHEE.sha256("demo") });
      this.saveAccounts(accounts);
    }
    this.session = { firm: "Holloway & Partners — Estate Law", email, hash: "" };
    let ws = localStorage.getItem(this.wsKey(email));
    if (ws) return JSON.parse(ws);

    const nw = { firm: this.session.firm, clients: [] };
    const mk = async (name) => {
      const c = await newClient(name, SAMPLE_TEXT);
      c.capsule = (await ORPHEE.Capsule.seal(SAMPLE_TEXT, 5, 3, 50)).serialize();
      c.status = "sealed";
      return c;
    };
    const c1 = await mk("Margaret Holloway");
    await c1.capsule.open();
    await c1.capsule.ask("Where were you born and what was the house like?");
    nw.clients.push(c1);
    const c2 = await mk("Kenji Watanabe");
    await c2.capsule.open();
    while (c2.capsule.remaining() > 0) await c2.capsule.ask("question");
    nw.clients.push(c2);
    this.saveWorkspace(email, nw);
    return nw;
  },
};

const SAMPLE_TEXT = [
  "I was born in Lyon in 1942, in an apartment above my father's bakery.",
  "During the war we hid bread in the cellar for the neighbours.",
  "My mother always said: one stitch done well is worth ten done fast.",
  "In 1965 I met Marcel at the village dance, and we planted three apple trees on the hill.",
  "The first one is called Rose. Marcel made plum tarts every Sunday.",
  "His soup recipe: leeks, one potato, broth, and above all fresh parsley at the end.",
  "Never tell the children you are lonely; tell them a story instead.",
  "Happiness hides in the small things of everyday life.",
].join(" ");

/* ---------- helpers ---------- */

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const short = (s, n = 18) => s ? s.slice(0, n) + "…" + s.slice(-6) : "—";

async function newClient(name, lifeText) {
  return {
    id: ORPHEE.randomHex(8),
    name,
    lifeText,
    createdAt: new Date().toISOString(),
    capsule: null, // sera scellée à la demande
    status: "draft",
  };
}

function clientStatus(c) { return c.status; }

/* ---------- rendu ---------- */

function render() {
  const route = location.hash || "#/";
  const app = $("#app");
  if (route.startsWith("#/workspace")) {
    if (!Store.session) { location.hash = "#/login"; return; }
    renderWorkspace(app, route);
  } else if (route.startsWith("#/login")) {
    renderLogin(app);
  } else {
    renderLanding(app);
  }
  renderHeader(route);
}

function renderHeader(route) {
  const firm = Store.session ? esc(Store.session.firm) : "";
  $("#topbar").innerHTML = `
    <a class="brand" href="#/">ORPHÉE</a>
    <nav>
      <a href="#/" class="${route === "#/" || route === "" ? "on" : ""}">${esc(t("navProduct"))}</a>
      ${Store.session ? `<a href="#/workspace" class="${route.startsWith("#/workspace") ? "on" : ""}">${firm}</a>`
        : `<a href="#/login" class="${route.startsWith("#/login") ? "on" : ""}">${esc(t("navFirm"))}</a>`}
    </nav>
    <div class="lang">
      <select id="langSel" aria-label="Language">
        ${LANGS.map(l => `<option value="${l}" ${l === CURRENT_LANG ? "selected" : ""}>${I18N[l].langName}</option>`).join("")}
      </select>
    </div>`;
  $("#langSel").onchange = (e) => {
    CURRENT_LANG = e.target.value;
    localStorage.setItem("orphee.lang", CURRENT_LANG);
    render();
  };
}

function renderLanding(app) {
  app.innerHTML = `
  <section class="hero">
    <h1>${esc(t("heroQuote"))}</h1>
    <p class="sub">${esc(t("heroSub"))}</p>
    <a class="btn primary" href="#/login">${esc(t("heroCta"))}</a>
    <p class="note">${esc(t("heroDemoNote"))}</p>
  </section>
  <section class="mech">
    <h2>${esc(t("mechTitle"))}</h2>
    <div class="grid4">
      ${[1, 2, 3, 4].map(i => `
        <article>
          <span class="num">0${i}</span>
          <h3>${esc(t("m" + i + "t"))}</h3>
          <p>${esc(t("m" + i + "d"))}</p>
        </article>`).join("")}
    </div>
  </section>
  <section class="proof">
    <h2>${esc(t("proofTitle"))}</h2>
    <table>
      <thead><tr><th></th><th>${esc(t("thGuarantees"))}</th><th>${esc(t("thReveals"))}</th></tr></thead>
      <tbody>
        ${[1, 2, 3, 4].map(i => `
          <tr><td class="p-name">${esc(t("p" + i + "t"))}</td>
              <td>${esc(t("p" + i + "g"))}</td>
              <td class="dim">${esc(t("p" + i + "h"))}</td></tr>`).join("")}
      </tbody>
    </table>
  </section>
  <footer>${esc(t("footNote"))}</footer>`;
}

function renderLogin(app) {
  let mode = "in";
  const draw = (err) => {
    app.innerHTML = `
    <section class="login">
      <h1>${esc(t("loginTitle"))}</h1>
      <p class="sub">${esc(t("loginSub"))}</p>
      ${err ? `<p class="err">${esc(err)}</p>` : ""}
      <form id="f">
        ${mode === "up" ? `<label>${esc(t("firmName"))}<input name="firm" type="text" autocomplete="organization"></label>` : ""}
        <label>${esc(t("email"))}<input name="email" type="email" autocomplete="email" required></label>
        <label>${esc(t("password"))}<input name="pass" type="password" autocomplete="current-password" required></label>
        <button class="btn primary" type="submit">${esc(mode === "up" ? t("createAccount") : t("signIn"))}</button>
      </form>
      <button class="btn ghost" id="demoBtn">${esc(t("demoAccess"))}</button>
      <p class="switch"><a href="#" id="switch">${esc(mode === "up" ? t("haveAccount") : t("noAccount"))}</a></p>
      <p class="note">${esc(t("noteDemoStorage"))}</p>
    </section>`;
    $("#switch").onclick = (e) => { e.preventDefault(); mode = mode === "in" ? "up" : "in"; draw(); };
    $("#f").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const email = (fd.get("email") || "").trim();
      const pass = fd.get("pass") || "";
      const firm = (fd.get("firm") || "").trim();
      if (!email || !pass || (mode === "up" && !firm)) return draw(t("errFill"));
      if (mode === "up") {
        const ok = await Store.createAccount(firm, email, pass);
        if (!ok) return draw(t("errExists"));
      }
      const acc = await Store.signIn(email, pass);
      if (!acc) return draw(t("errBad"));
      location.hash = "#/workspace";
    };
    $("#demoBtn").onclick = async () => {
      await Store.seedDemo();
      location.hash = "#/workspace";
    };
  };
  draw();
}

function renderWorkspace(app, route) {
  const ws = Store.loadWorkspace(Store.session.email);
  const m = route.match(/^#\/client\/([a-f0-9]+)/);
  if (m) {
    const c = ws.clients.find(x => x.id === m[1]);
    if (c) return renderClientDetail(app, ws, c);
  }
  app.innerHTML = `
  <section class="ws">
    <div class="ws-head">
      <h1>${esc(t("wsClients"))}</h1>
      <button class="btn" id="newBtn">+ ${esc(t("wsNewClient"))}</button>
    </div>
    <form id="newForm" class="hidden card">
      <label>${esc(t("clientName"))}<input name="name" required></label>
      <label>${esc(t("lifeText"))}<textarea name="text" rows="4"></textarea></label>
      <button class="btn primary" type="submit">${esc(t("create"))}</button>
    </form>
    ${ws.clients.length === 0 ? `<p class="empty">${esc(t("empty"))}</p>` : `
    <table class="clients">
      <thead><tr>
        <th>${esc(t("colClient"))}</th><th>${esc(t("colStatus"))}</th>
        <th>${esc(t("colTokens"))}</th><th>${esc(t("colSince"))}</th>
      </tr></thead>
      <tbody>
        ${ws.clients.map(c => `
          <tr data-id="${c.id}" class="rowlink">
            <td>${esc(c.name)}</td>
            <td><span class="badge st-${c.status}">${esc(t("st" + c.status.charAt(0).toUpperCase() + c.status.slice(1)))}</span></td>
            <td>${c.capsule ? `${c.capsule.remaining()} / ${c.capsule.nTokens}` : "—"}</td>
            <td>${new Date(c.createdAt).toLocaleDateString()}</td>
          </tr>`).join("")}
      </tbody>
    </table>`}
  </section>`;
  $("#newBtn").onclick = () => $("#newForm").classList.toggle("hidden");
  $("#newForm").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const name = (fd.get("name") || "").trim();
    const text = (fd.get("text") || "").trim() || SAMPLE_TEXT;
    if (!name) return;
    const c = await newClient(name, text);
    ws.clients.push(c);
    Store.saveWorkspace(Store.session.email, ws);
    location.hash = "#/client/" + c.id;
  };
  document.querySelectorAll(".rowlink").forEach(tr => {
    tr.onclick = () => { location.hash = "#/client/" + tr.dataset.id; };
  });
}

async function renderClientDetail(app, ws, c) {
  const cap = c.capsule ? ORPHEE.Capsule.from(c.capsule) : null;
  const T = c.capsule ? `${cap.remaining()} / ${cap.nTokens}` : "—";

  const logRows = cap && cap.log.length ? cap.log.map(r => `
    <tr><td>${r.index + 1}</td>
        <td class="mono">${short(r.qHash)}</td>
        <td>${esc(r.answer)}</td>
        <td class="mono">${short(r.token)}</td>
        <td class="mono">${short(r.sig)}</td></tr>`).join("")
    : `<tr><td colspan="5" class="empty">${esc(t("clLogEmpty"))}</td></tr>`;

  const cert = cap && cap.certificate ? `
    <div class="card cert">
      <h3>${esc(t("clCertTitle"))}</h3>
      <dl>
        <dt>${esc(t("certQueries"))}</dt><dd>${cap.certificate.queries}</dd>
        <dt>${esc(t("certFrag"))}</dt><dd>${cap.certificate.destroyed}</dd>
        <dt>${esc(t("certAtt"))}</dt><dd class="mono">${short(cap.certificate.attestation, 24)}</dd>
      </dl>
      <pre class="mono">${esc(cap.certificate.payload)}</pre>
    </div>` : "";

  const actions = [];
  if (c.status === "draft") actions.push(`<button class="btn primary" id="sealBtn">${esc(t("clSeal"))}</button>`);
  if (c.status === "sealed") actions.push(`<button class="btn primary" id="openBtn">${esc(t("clOpen"))}</button>`);
  if (c.status === "open") actions.push(`<button class="btn danger" id="closeBtn">${esc(t("clClose"))}</button>`);

  app.innerHTML = `
  <section class="ws">
    <p><a href="#/workspace">← ${esc(t("clBack"))}</a></p>
    <div class="ws-head">
      <h1>${esc(c.name)}</h1>
      <span class="badge big st-${c.status}">${esc(t("st" + c.status.charAt(0).toUpperCase() + c.status.slice(1)))}</span>
    </div>
    ${c.status === "sealed" ? `<p class="note">${esc(t("clSealedNote"))}</p>` : ""}
    ${cap ? `
    <div class="card">
      <h3>${esc(t("clCapsule"))}</h3>
      <dl>
        <dt>${esc(t("clCommitment"))}</dt><dd class="mono">${short(cap.commitment, 20)}</dd>
        <dt>${esc(t("clRoot"))}</dt><dd class="mono">${short(cap.root, 20)}</dd>
        <dt>${esc(t("clThreshold"))}</dt><dd>${cap.kThreshold} / ${cap.nFragments}</dd>
        <dt>${esc(t("clBudget"))}</dt><dd>${T}</dd>
      </dl>
      <div class="actions">${actions.join("")}</div>
    </div>` : ""}
    ${cap && cap.status === "open" ? `
    <div class="card">
      <h3>${esc(t("clAskTitle"))}</h3>
      <p class="note">${esc(t("clQuorum"))}</p>
      <p class="note">${esc(t("clRetrieval"))}</p>
      <form id="askForm">
        <label>${esc(t("clQuestion"))}<input name="q" required></label>
        <button class="btn primary" type="submit">${esc(t("clAsk"))}</button>
      </form>
      <p class="err hidden" id="askErr"></p>
    </div>` : ""}
    <div class="card">
      <h3>${esc(t("clLog"))}</h3>
      <table>
        <thead><tr><th>${esc(t("colN"))}</th><th>${esc(t("colQH"))}</th>
          <th>${esc(t("colA"))}</th><th>${esc(t("colToken"))}</th><th>${esc(t("colSig"))}</th></tr></thead>
        <tbody>${logRows}</tbody>
      </table>
    </div>
    ${cert}
  </section>`;

  const save = () => {
    c.capsule = cap ? cap.serialize() : null;
    c.status = c.capsule ? c.capsule.status : "draft";
    Store.saveWorkspace(Store.session.email, ws);
  };

  const sealBtn = $("#sealBtn");
  if (sealBtn) sealBtn.onclick = async () => {
    c.capsule = (await ORPHEE.Capsule.seal(c.lifeText || SAMPLE_TEXT, 5, 3, 50)).serialize();
    c.status = "sealed";
    Store.saveWorkspace(Store.session.email, ws);
    render();
  };

  const openBtn = $("#openBtn");
  if (openBtn) openBtn.onclick = async () => {
    const live = ORPHEE.Capsule.from(c.capsule);
    await live.open();
    c.capsule = live.serialize();
    c.status = live.status;
    Store.saveWorkspace(Store.session.email, ws);
    render();
  };

  const closeBtn = $("#closeBtn");
  if (closeBtn) closeBtn.onclick = async () => {
    if (!confirm(t("confirmClose"))) return;
    const live = ORPHEE.Capsule.from(c.capsule);
    await live.close();
    c.capsule = live.serialize();
    c.status = live.status;
    Store.saveWorkspace(Store.session.email, ws);
    render();
  };

  const askForm = $("#askForm");
  if (askForm) askForm.onsubmit = async (e) => {
    e.preventDefault();
    const q = new FormData(e.target).get("q").trim();
    if (!q) return;
    const live = ORPHEE.Capsule.from(c.capsule);
    const rec = await live.ask(q);
    c.capsule = live.serialize();
    c.status = live.status;
    Store.saveWorkspace(Store.session.email, ws);
    if (!rec) { $("#askErr").textContent = t("errNoTokens"); $("#askErr").classList.remove("hidden"); }
    render();
  };
}

/* ---------- démarrage ---------- */

window.addEventListener("hashchange", render);
window.addEventListener("DOMContentLoaded", render);
