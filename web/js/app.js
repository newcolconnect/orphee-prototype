/* ORPHÉE — application (routing, cabinet, cycle capsule) branchée sur l'API réelle. */
"use strict";

/* ---------- constantes ---------- */

const SAMPLE_LIFE =
  "Je suis né à Bordeaux en 1942, dans une maison de la rue Notre-Dame. " +
  "Pendant la guerre, mon père cachait du pain dans la cave pour les voisins. " +
  "Ma mère disait toujours : un point fait à temps en vaut dix. " +
  "En 1965, j'ai rencontré Marie au bal du village, et nous avons planté trois cerisiers sur la colline. " +
  "La première s'appelle Rose. Chaque dimanche, je préparais une tarte aux prunes. " +
  "Ma recette de soupe : poireaux, une pomme de terre, du bouillon, et surtout du persil frais à la fin. " +
  "Ne dites jamais aux enfants que vous êtes seul ; racontez-leur une histoire. " +
  "Le bonheur se cache dans les petites choses du quotidien.";

/* ---------- helpers ---------- */

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

function sessionFirmLabel() {
  const f = OrpheeAPI.firm();
  return (f && (f.name || f.firm)) || "Cabinet";
}

function vetoSecondsLeft(iso) {
  if (!iso) return 0;
  const ms = new Date(iso).getTime() - Date.now();
  return ms > 0 ? Math.ceil(ms / 1000) : 0;
}

/* ---------- routing ---------- */

function parseRoute() {
  const h = (location.hash || "#/").replace(/\/$/, "") || "#/";
  if (h === "#/" || h === "#") return { page: "home" };
  if (h.startsWith("#/connexion") || h.startsWith("#/login")) return { page: "auth" };
  if (h.startsWith("#/verifier")) return { page: "verify" };
  if (h.startsWith("#/notaire")) return { page: "notary" };
  if (h.startsWith("#/cabinet")) return { page: "cabinet" };
  const m = h.match(/^#\/client\/([a-f0-9-]+)/i);
  if (m) return { page: "client", id: m[1] };
  return { page: "home" };
}

/* ---------- barre supérieure ---------- */

function renderTopbar(route) {
  const firm = sessionFirmLabel();
  const logged = OrpheeAPI.isLogged();
  $("#topbar").innerHTML = `
    <div class="topbar-inner">
      <a class="brand" href="#/">
        <span class="brand-mark">◯</span><span class="brand-word">ORPHÉE</span>
      </a>
      <nav class="nav">
        <a class="nav-link${route.page === "home" ? " on" : ""}" href="#/">Produit</a>
        <a class="nav-link${route.page === "verify" ? " on" : ""}" href="#/verifier">Vérifier</a>
        <a class="nav-link${route.page === "notary" ? " on" : ""}" href="#/notaire">Notaires</a>
        ${
          logged
            ? `<a class="nav-link${route.page === "cabinet" || route.page === "client" ? " on" : ""}" href="#/cabinet">Cabinet</a>
               <span class="nav-firm" title="${UI.esc(firm)}">${UI.esc(firm)}</span>`
            : `<a class="nav-link${route.page === "auth" ? " on" : ""}" href="#/connexion">Connexion</a>`
        }
      </nav>
      <div>
        ${
          logged
            ? `<button type="button" class="btn btn-ghost btn-sm" id="logoutBtn">Déconnexion</button>`
            : `<a class="btn btn-primary btn-sm" href="#/connexion">Espace cabinet</a>`
        }
      </div>
    </div>`;
  const lb = $("#logoutBtn");
  if (lb) {
    lb.onclick = async () => {
      try { await OrpheeAPI.logout(); } catch (_) {}
      OrpheeAPI.clear();
      UI.toast("Déconnecté.", "info");
      location.hash = "#/";
    };
  }
}

/* ---------- accueil ---------- */

function renderHome(app) {
  const proofs = [
    ["01", "Sceau vérifiable", "L'engagement SHA-256 prouve l'existence de la mémoire sans jamais la révéler."],
    ["02", "Budget fini", "Un capital de jetons à usage unique : chaque question en brûle un, irréversiblement."],
    ["03", "Quorum de décès", "Le décès est attesté par un quorum de notaires, avec délai de veto et preuve de vie."],
    ["04", "Effacement prouvé", "À l'extinction, les fragments sont détruits et un certificat public est émis."],
  ];
  const steps = [
    ["Sceller", "Le cabinet dépose le texte de vie. Il est chiffré, découpé en fragments et scellé derrière un engagement."],
    ["Attester", "Les notaires attestent le décès ; le délai de veto laisse à l'émetteur la possibilité de prouver qu'il vit."],
    ["Interroger", "Les héritiers posent leurs questions : chaque réponse est extraite du texte scellé, signée et journalisée."],
  ];

  app.innerHTML = `
    <section class="hero">
      <div class="hero-copy">
        <p class="eyebrow"><span class="dot"></span>Mémoire scellée · transmission souveraine</p>
        <h1>On n'hérite pas des réponses.<br><em>On hérite du droit de questionner.</em></h1>
        <p class="lead">ORPHÉE scelle une mémoire personnelle dans une capsule non copiable.
          Vos héritiers reçoivent un budget de questions fini, chaque réponse est signée,
          et l'extinction laisse un certificat d'effacement vérifiable.</p>
        <div class="hero-cta">
          <a class="btn btn-primary btn-lg" href="#/connexion">Ouvrir un cabinet</a>
          <a class="btn btn-ghost btn-lg" href="#/verifier">Vérifier une capsule</a>
        </div>
        <div class="hero-meta">
          <span>Budget de jetons</span><span>Quorum de notaires</span><span>Preuve d'effacement</span>
        </div>
      </div>
      <div class="hero-art">
        <div class="seal">
          <div class="seal-halo"></div>
          <div class="seal-ring r1"></div>
          <div class="seal-ring r2"></div>
          <div class="seal-ring r3"></div>
          <div class="seal-ring r4"></div>
          <div class="seal-core"><span>◯</span></div>
          <span class="seal-tag t1">Sceau SHA-256</span>
          <span class="seal-tag t2">Quorum m/n</span>
          <span class="seal-tag t3">Jetons à usage unique</span>
          <span class="seal-tag t4">Certificat d'effacement</span>
        </div>
      </div>
    </section>

    <section class="proofs">
      ${proofs.map(([n, title, text]) => `
        <article class="proof">
          <span class="proof-num">${n}</span>
          <h3>${title}</h3>
          <p>${text}</p>
        </article>`).join("")}
    </section>

    <section class="how">
      <div class="how-head">
        <h2>Trois gestes, aucune fuite</h2>
        <p>Le contenu ne quitte jamais l'enceinte du cabinet. Ce qui circule est une preuve, pas une donnée.</p>
      </div>
      <div class="steps">
        ${steps.map(([title, text], i) => `
          <article class="step">
            <div class="step-num">${i + 1}</div>
            <h3>${title}</h3>
            <p>${text}</p>
          </article>`).join("")}
      </div>
    </section>

    <section class="cta-band">
      <div>
        <h2>Une mémoire qui s'éteint avec une preuve.</h2>
        <p>Ouvrez un cabinet de démonstration et déroulez le cycle complet : sceau, quorum, questions, certificat.</p>
      </div>
      <a class="btn btn-primary btn-lg" href="#/connexion">Essayer la démo</a>
    </section>`;
}

/* ---------- connexion ---------- */

function renderAuth(app) {
  let mode = "in";
  const draw = (err) => {
    app.innerHTML = `
      <section class="auth page">
        <aside class="auth-quote">
          <blockquote>« On n'hérite pas des réponses. <em>On hérite du droit de questionner.</em> »</blockquote>
          <span class="sign">ORPHÉE · cabinet</span>
        </aside>
        <div class="auth-form">
          <div class="tabs">
            <button type="button" class="tab${mode === "in" ? " active" : ""}" data-tab="in">Connexion</button>
            <button type="button" class="tab${mode === "up" ? " active" : ""}" data-tab="up">Créer un cabinet</button>
          </div>
          <h2>${mode === "in" ? "Connexion" : "Créer un cabinet"}</h2>
          <p class="sub">Accès sécurisé au cabinet.</p>
          ${err ? `<p class="banner banner-danger">${UI.esc(err)}</p>` : ""}
          <form class="form" id="authForm">
            ${mode === "up" ? `<label class="field"><span>Nom du cabinet</span><input name="firm" required autocomplete="organization"></label>` : ""}
            <label class="field"><span>Courriel</span><input name="email" type="email" required autocomplete="email"></label>
            <label class="field"><span>Mot de passe</span><input name="pass" type="password" required minlength="12" autocomplete="${mode === "up" ? "new-password" : "current-password"}"></label>
            <button class="btn btn-primary btn-block" type="submit">${mode === "in" ? "Entrer" : "Créer le cabinet"}</button>
          </form>
          <button class="btn btn-ghost btn-block" type="button" id="demoBtn" style="margin-top:0.6rem">Accès démo (cabinet fictif)</button>
        </div>
      </section>`;
    $$(".tab", app).forEach((b) => {
      b.onclick = () => { mode = b.dataset.tab; draw(); };
    });
    $("#authForm", app).onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        let r;
        if (mode === "up") {
          r = await OrpheeAPI.register(
            (fd.get("firm") || "").trim(),
            (fd.get("email") || "").trim(),
            fd.get("pass")
          );
        } else {
          r = await OrpheeAPI.login((fd.get("email") || "").trim(), fd.get("pass"));
        }
        OrpheeAPI.setSession(r.token, { name: r.firm, email: r.email });
        UI.toast("Bienvenue, " + r.firm + ".", "success");
        location.hash = "#/cabinet";
      } catch (ex) {
        draw(ex.message || "Erreur d'authentification.");
      }
    };
    $("#demoBtn", app).onclick = async () => {
      try {
        const r = await OrpheeAPI.demo();
        OrpheeAPI.setSession(r.token, { name: r.firm, email: r.email });
        UI.toast("Cabinet démo prêt.", "success");
        location.hash = "#/cabinet";
      } catch (ex) {
        draw(ex.message || "Démo indisponible.");
      }
    };
  };
  draw();
}

/* ---------- cabinet ---------- */

function clientRow(c) {
  const total = c.tokens_total || 0;
  const left = c.tokens_left;
  const pct = total && left != null ? Math.round((left / total) * 100) : 0;
  return `
    <button type="button" class="client-row" data-id="${UI.esc(c.id)}">
      <span class="client-avatar">${UI.esc(UI.initials(c.name))}</span>
      <span class="client-main">
        <strong>${UI.esc(c.name)}</strong>
        <span>${UI.badge(c.status)} · créé le ${UI.fmtDay(c.created_at)}</span>
      </span>
      <span class="client-budget">
        ${left != null
          ? `<span class="mini-bar"><i style="width:${pct}%"></i></span><small>${left}/${total} jetons</small>`
          : `<small>Non scellée</small>`}
      </span>
      <span class="chev">›</span>
    </button>`;
}

async function renderCabinet(app) {
  if (!OrpheeAPI.isLogged()) {
    location.hash = "#/connexion";
    return;
  }
  app.innerHTML = `<div class="page"><div class="loading"><div class="spinner"></div><span>Chargement du cabinet…</span></div></div>`;
  let clients = [];
  try {
    clients = await OrpheeAPI.listClients();
  } catch (ex) {
    app.innerHTML = `<section class="page narrow"><p class="banner banner-danger">${UI.esc(ex.message)}</p></section>`;
    return;
  }
  const openN = clients.filter((c) => c.status === "open").length;
  const sealedN = clients.filter((c) => c.status === "sealed").length;
  const closedN = clients.filter((c) => c.status === "closed").length;

  app.innerHTML = `
    <section class="page">
      <div class="page-head">
        <div><h1 class="page-title">Cabinet</h1><p class="page-sub">${UI.esc(sessionFirmLabel())}</p></div>
        <button type="button" class="btn btn-primary" id="newClientBtn">+ Nouveau client</button>
      </div>
      <div class="stats">
        <div class="stat"><div class="stat-label">Clients</div><div class="stat-value">${clients.length}</div></div>
        <div class="stat"><div class="stat-label">Ouvertes</div><div class="stat-value">${openN}</div></div>
        <div class="stat"><div class="stat-label">Scellées</div><div class="stat-value">${sealedN}</div></div>
        <div class="stat"><div class="stat-label">Effacées</div><div class="stat-value">${closedN}</div></div>
      </div>
      <div class="panel" id="newPanel" hidden>
        <div class="panel-head"><h2>Nouveau client</h2></div>
        <form class="form" id="newClientForm">
          <label class="field"><span>Nom</span><input name="name" required></label>
          <label class="field"><span>Texte de vie (optionnel — scelle tout de suite)</span><textarea name="text" rows="4" placeholder="${UI.esc(SAMPLE_LIFE.slice(0, 80))}…"></textarea></label>
          <label class="field"><span>Jetons</span><input name="tokens" type="number" min="1" max="500" value="50"></label>
          <div class="form-inline">
            <button class="btn btn-primary" type="submit">Créer</button>
            <button class="btn btn-ghost" type="button" id="cancelNew">Annuler</button>
          </div>
        </form>
      </div>
      ${
        clients.length === 0
          ? `<div class="empty panel"><div class="empty-seal">◎</div><h3>Aucun client</h3><p>Créez un dossier, scellez une mémoire, simulez le quorum puis posez des questions.</p>
             <button class="btn btn-primary" id="emptyNew">Créer le premier client</button></div>`
          : `<div class="client-list panel">${clients.map(clientRow).join("")}</div>`
      }
    </section>`;

  $("#newClientBtn").onclick = () => { $("#newPanel").hidden = false; };
  const en = $("#emptyNew");
  if (en) en.onclick = () => { $("#newPanel").hidden = false; };
  $("#cancelNew").onclick = () => { $("#newPanel").hidden = true; };
  $$(".client-row", app).forEach((row) => {
    row.onclick = () => { location.hash = "#/client/" + row.dataset.id; };
  });
  $("#newClientForm").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const name = (fd.get("name") || "").trim();
    const text = (fd.get("text") || "").trim();
    const tokens = parseInt(fd.get("tokens"), 10) || 50;
    try {
      const c = await OrpheeAPI.createClient(name, text || null, text ? tokens : null);
      UI.toast("Client créé.", "success");
      location.hash = "#/client/" + c.id;
    } catch (ex) {
      UI.toast(ex.message, "error");
    }
  };
}

/* ---------- fiche client ---------- */

async function renderClient(app, id, silent = false) {
  if (!OrpheeAPI.isLogged()) {
    location.hash = "#/connexion";
    return;
  }
  const scrollY = window.scrollY;
  if (!silent) app.innerHTML = `<div class="page"><div class="loading"><div class="spinner"></div><span>Ouverture du dossier…</span></div></div>`;
  let client;
  try {
    client = await OrpheeAPI.getClient(id);
  } catch (ex) {
    app.innerHTML = `<section class="page narrow"><p class="banner banner-danger">${UI.esc(ex.message)}</p></section>`;
    return;
  }
  let state = null;
  let reqs = [];
  if (client.status && client.status !== "draft") {
    try { state = await OrpheeAPI.state(id); } catch (_) { state = null; }
    if (state && state.status === "sealed") {
      try { reqs = await OrpheeAPI.attestationRequests(id); } catch (_) { reqs = []; }
    }
  }
  drawClient(app, client, state, reqs);
  if (silent) window.scrollTo(0, scrollY);
}

function drawClient(app, client, state, reqs = []) {
  const id = client.id;
  const st = (state && state.status) || client.status;
  const cancelled = state && state.cancelled;
  const left = state ? state.tokens_left : (client.tokens_left ?? 0);
  const tot = state ? state.n_tokens : (client.tokens_total ?? 50);
  const quorum = state ? state.quorum_m : 3;
  const atts = state ? state.attestations : 0;
  const vetoLeft = vetoSecondsLeft(state && state.veto_ends_at);

  const reqRows = (reqs || []).map((r) => `
    <div class="quorum-row">
      <span class="quorum-name">${UI.esc(r.notary_name || r.notary_email)}</span>
      <span class="badge-mini st-${r.status}">${r.status === "signed" ? "signée" : r.status === "declined" ? "refusée" : "en attente"}</span>
    </div>`).join("");

  const qa =
    state && state.queries && state.queries.length
      ? state.queries.map((q) => `
          <article class="qa">
            <div class="qa-head"><span class="qa-index">#${q.index + 1}</span><span class="qa-q">empreinte ${UI.short(q.question_hash, 16)}</span></div>
            ${(q.excerpts && q.excerpts.length ? q.excerpts : [{ rank: 1, text: q.answer }])
              .map((e) => `<blockquote class="qa-answer">${UI.esc(e.text)}<cite>extrait n° ${e.rank}</cite></blockquote>`)
              .join("")}
            <div class="qa-meta"><span class="token-pill">jeton ${UI.short(q.token, 12)}</span><span>sig ${UI.short(q.signature, 12)}</span></div>
          </article>`).join("")
      : `<p class="empty">Aucune question pour l'instant.</p>`;

  const cert = state && state.certificate
    ? `<div class="cert-card panel">
        <div class="cert-seal">EFFACÉ</div>
        <div><h3>Certificat d'effacement</h3>
        <p>${state.certificate.queries_answered} réponse${state.certificate.queries_answered > 1 ? "s" : ""} · ${state.certificate.fragments_destroyed} fragment${state.certificate.fragments_destroyed > 1 ? "s" : ""} détruit${state.certificate.fragments_destroyed > 1 ? "s" : ""}</p>
        <button type="button" class="btn btn-ghost btn-sm" data-copy="${UI.esc(state.certificate.attestation)}">Copier l'attestation</button></div>
      </div>`
    : "";

  app.innerHTML = `
    <section class="page">
      <a class="back" href="#/cabinet">← Retour au cabinet</a>
      <div class="detail-head">
        <div><h1 class="page-title">${UI.esc(client.name)}</h1><p class="page-sub">Capsule ${state ? UI.short(state.capsule_id, 18) : "—"}</p></div>
        <div class="detail-actions">${UI.badge(st, cancelled)}</div>
      </div>

      ${
        st === "draft"
          ? `<div class="panel action-panel">
              <h2 class="action-title">Sceller la mémoire</h2>
              <p class="action-sub">Collez le texte de vie (40 caractères minimum). Il ne sera jamais affiché en clair après le sceau.</p>
              <form class="form" id="sealForm">
                <label class="field"><span>Texte de vie</span><textarea name="text" rows="6" required>${UI.esc(SAMPLE_LIFE)}</textarea></label>
                <label class="field"><span>Budget de questions</span><input name="tokens" type="number" value="50" min="1" max="500"></label>
                <button class="btn btn-primary" type="submit">Sceller la capsule</button>
              </form>
            </div>`
          : ""
      }

      ${
        state
          ? `<div class="detail-grid">
              <div class="panel capsule-panel">
                <div class="capsule-visual">${UI.ring(left, tot)}</div>
                <p class="capsule-caption"><strong>${left}</strong> questions restantes sur ${tot}</p>
                <dl class="facts">
                  <div><dt>Engagement</dt><dd><code>${UI.short(state.commitment, 14)}</code>
                    <button type="button" class="copy-mini" data-copy="${UI.esc(state.commitment)}">⧉</button></dd></div>
                  <div><dt>Racine jetons</dt><dd><code>${UI.short(state.root, 14)}</code></dd></div>
                  <div><dt>Fragments</dt><dd>${state.k_threshold} / ${state.n_fragments}</dd></div>
                </dl>
              </div>
              <div class="panel action-panel">
                ${
                  st === "sealed" && !cancelled
                    ? `<h2 class="action-title">Ouverture (quorum)</h2>
                       <p class="action-sub">Adressez une demande nominative à ${quorum} notaires inscrits. Chacun signe depuis son portail. Le veto court dès la première signature.</p>
                       <div class="quorum-track">
                         <div class="mini-bar"><i style="width:${Math.min(100, (atts / quorum) * 100)}%"></i></div>
                         <div class="quorum-meta"><span>${atts} / ${quorum} attestations signées</span></div>
                       </div>
                       <div class="form-inline" style="margin:0.8rem 0">
                         <input id="notaryEmail" type="email" placeholder="adresse du notaire (ex. n0@test.fr)">
                         <button type="button" class="btn btn-ghost btn-sm" id="reqBtn">Demander l'attestation</button>
                       </div>
                       <div class="quorum-list">${reqRows || `<p class="empty">Aucune demande adressée.</p>`}</div>
                       ${vetoLeft > 0 ? `<div class="veto-box"><span>Délai de veto</span><strong>${vetoLeft}s</strong></div>` : ""}
                       <div class="form-inline" style="margin-top:0.8rem">
                         <button type="button" class="btn btn-primary" id="openBtn">Ouvrir la capsule</button>
                         <button type="button" class="btn btn-ghost" id="polBtn">Preuve de vie</button>
                       </div>`
                    : ""
                }
                ${
                  st === "open"
                    ? `<h2 class="action-title">Poser une question</h2>
                       <p class="action-sub">Chaque question brûle un jeton irréversiblement.</p>
                       <form class="ask-form" id="askForm">
                         <input name="q" placeholder="Votre question…" required>
                         <button class="btn btn-primary" type="submit">Interroger</button>
                       </form>`
                    : ""
                }
                ${st === "open" && left > 0 ? `<button type="button" class="btn btn-danger btn-sm" id="closeBtn" style="margin-top:0.6rem">Fermer manuellement</button>` : ""}
                ${cancelled ? `<p class="banner banner-danger">Ouverture annulée par preuve de vie.</p>` : ""}
                ${st === "closed" ? `<p class="banner banner-success">Capsule fermée · certificat émis.</p>` : ""}
              </div>
            </div>
            <div class="panel"><div class="panel-head"><h2>Journal des réponses</h2></div><div class="qa-list">${qa}</div></div>
            ${cert}
            <details class="audit panel"><summary>Journal d'audit</summary><div class="audit-list" id="auditList">Chargement…</div></details>`
          : ""
      }
    </section>`;

  $$("[data-copy]", app).forEach((btn) => {
    btn.onclick = () => UI.copy(btn.dataset.copy);
  });

  const sealF = $("#sealForm", app);
  if (sealF) {
    sealF.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(sealF);
      try {
        await OrpheeAPI.seal(id, client.name, fd.get("text"), parseInt(fd.get("tokens"), 10) || 50);
        UI.toast("Capsule scellée.", "success");
        await renderClient(app, id, true);
      } catch (ex) { UI.toast(ex.message, "error"); }
    };
  }

  const reqBtn = $("#reqBtn", app);
  if (reqBtn) {
    reqBtn.onclick = async () => {
      const email = ($("#notaryEmail", app).value || "").trim();
      if (!email) return;
      try {
        await OrpheeAPI.attest(id, email);
        UI.toast("Demande adressée au notaire.", "success");
        await renderClient(app, id, true);
      } catch (ex) { UI.toast(ex.message, "error"); }
    };
  }

  const openB = $("#openBtn", app);
  if (openB) {
    openB.onclick = async () => {
      try {
        await OrpheeAPI.open(id);
        UI.toast("Capsule ouverte.", "success");
        await renderClient(app, id, true);
      } catch (ex) {
        UI.toast(ex.message, "error");
        if (ex.message && ex.message.includes("veto")) setTimeout(() => renderClient(app, id, true), 1200);
      }
    };
  }

  const polB = $("#polBtn", app);
  if (polB) {
    polB.onclick = async () => {
      try {
        await OrpheeAPI.proofOfLife(id);
        UI.toast("Preuve de vie enregistrée — ouverture bloquée.", "info");
        await renderClient(app, id, true);
      } catch (ex) { UI.toast(ex.message, "error"); }
    };
  }

  const askF = $("#askForm", app);
  if (askF) {
    askF.onsubmit = async (e) => {
      e.preventDefault();
      const q = (new FormData(askF).get("q") || "").trim();
      if (!q) return;
      try {
        const res = await OrpheeAPI.ask(id, q);
        if (res.answered) {
          UI.toast("Réponse signée · jeton #" + (res.query.index + 1) + " · " + res.query.excerpts.length + " extrait(s)", "success");
        } else {
          UI.toast(res.reason || "Le texte scellé ne parle pas de cela — aucun jeton brûlé.", "info");
        }
        askF.reset();
        await renderClient(app, id, true);
      } catch (ex) { UI.toast(ex.message, "error"); }
    };
  }

  const closeB = $("#closeBtn", app);
  if (closeB) {
    closeB.onclick = async () => {
      try {
        await OrpheeAPI.close(id);
        UI.toast("Capsule fermée.", "success");
        await renderClient(app, id, true);
      } catch (ex) { UI.toast(ex.message, "error"); }
    };
  }

  const auditEl = $("#auditList", app);
  if (auditEl) {
    OrpheeAPI.audit(id)
      .then((events) => {
        auditEl.innerHTML = events.length
          ? events.map((e) => `<div class="audit-item"><time>${UI.fmtDate(e.at)}</time>
              <span class="audit-kind">${UI.esc(e.kind)}</span><span>${UI.esc(e.detail || "")}</span></div>`).join("")
          : "<span>Aucun événement.</span>";
      })
      .catch(() => { auditEl.textContent = "Audit indisponible."; });
  }

  if (vetoLeft > 0) {
    const end = new Date(state.veto_ends_at).getTime();
    const box = app.querySelector(".veto-box strong");
    const tick = () => {
      if (location.hash !== "#/client/" + id) return;
      const leftS = Math.ceil((end - Date.now()) / 1000);
      if (leftS <= 0) { renderClient(app, id, true); return; }
      if (box) box.textContent = leftS + "s";
      setTimeout(tick, 500);
    };
    setTimeout(tick, 500);
  }
}

/* ---------- portail notaire ---------- */

async function renderNotary(app) {
  const api = OrpheeAPI.notary;
  if (!api.isLogged()) {
    renderNotaryAuth(app);
    return;
  }
  const me = api.me() || {};
  app.innerHTML = `<div class="page"><div class="loading"><div class="spinner"></div><span>Chargement des demandes…</span></div></div>`;
  let reqs = [];
  try {
    reqs = await api.requests();
  } catch (ex) {
    app.innerHTML = `<section class="page narrow"><p class="banner banner-danger">${UI.esc(ex.message)}</p>
      <button class="btn btn-ghost" id="nl">Se reconnecter</button></section>`;
    $("#nl", app).onclick = () => { api.clear(); render(); };
    return;
  }
  const rows = reqs.length
    ? reqs.map((r) => `
        <article class="panel" style="margin-bottom:0.9rem">
          <div class="detail-head" style="margin-bottom:0.4rem">
            <div>
              <h3 style="margin:0">${UI.esc(r.emitter)}</h3>
              <p class="page-sub" style="margin:0.2rem 0">Cabinet ${UI.esc(r.firm)} · engagement <code>${UI.short(r.commitment, 16)}</code> · époque ${r.epoch}</p>
            </div>
            <span class="badge-mini st-${r.status}">${r.status === "signed" ? "signée" : r.status === "declined" ? "refusée" : "en attente"}</span>
          </div>
          ${r.status === "pending" ? `<div class="form-inline">
            <button type="button" class="btn btn-primary btn-sm signBtn" data-id="${r.id}">Attester le décès</button>
            <button type="button" class="btn btn-ghost btn-sm declBtn" data-id="${r.id}">Refuser</button>
          </div>` : `<p class="page-sub" style="margin:0">Signature enregistrée le ${new Date(r.signed_at || r.created_at).toLocaleString()}</p>`}
        </article>`).join("")
    : `<p class="empty">Aucune demande d'attestation.</p>`;

  app.innerHTML = `
    <section class="page narrow">
      <div class="detail-head">
        <div><h1 class="page-title">${UI.esc(me.name || "Notaire")}</h1>
        <p class="page-sub">${UI.esc(me.office || "")} · ${UI.esc(me.email || "")} · portail notaire</p></div>
        <button class="btn btn-ghost btn-sm" id="nout">Déconnexion</button>
      </div>
      <p class="page-sub">Vous ne voyez jamais le texte scellé. Vous attestez, ou refusez, la mort de l'émetteur pour chaque demande qui vous est adressée.</p>
      ${rows}
    </section>`;

  $("#nout", app).onclick = () => { api.clear(); render(); };
  $$(".signBtn", app).forEach((b) => {
    b.onclick = async () => {
      try {
        await api.sign(b.dataset.id);
        UI.toast("Attestation signée.", "success");
        await renderNotary(app);
      } catch (ex) { UI.toast(ex.message, "error"); }
    };
  });
  $$(".declBtn", app).forEach((b) => {
    b.onclick = async () => {
      try {
        await api.decline(b.dataset.id);
        UI.toast("Demande refusée.", "info");
        await renderNotary(app);
      } catch (ex) { UI.toast(ex.message, "error"); }
    };
  });
}

function renderNotaryAuth(app) {
  const api = OrpheeAPI.notary;
  let mode = "in";
  const draw = (err) => {
    app.innerHTML = `
    <section class="page narrow">
      <h1 class="page-title">Portail notaire</h1>
      <p class="page-sub">Identité distincte de celle du cabinet. Vous recevez des demandes nominatives et signez, ou refusez, chaque attestation.</p>
      ${err ? `<p class="banner banner-danger">${UI.esc(err)}</p>` : ""}
      <form class="form panel" id="nForm">
        ${mode === "up" ? `<label class="field"><span>Nom</span><input name="name" required></label>
        <label class="field"><span>Étude</span><input name="office"></label>` : ""}
        <label class="field"><span>Adresse électronique</span><input name="email" type="email" required></label>
        <label class="field"><span>Mot de passe${mode === "up" ? " (12 caractères minimum)" : ""}</span><input name="password" type="password" required></label>
        <button class="btn btn-primary" type="submit">${mode === "up" ? "Créer mon accès notaire" : "Se connecter"}</button>
      </form>
      <p style="text-align:center;margin-top:1rem"><a href="#" id="nSwitch">${mode === "up" ? "J'ai déjà un accès notaire" : "Créer un accès notaire"}</a></p>
    </section>`;
    $("#nSwitch", app).onclick = (e) => { e.preventDefault(); mode = mode === "in" ? "up" : "in"; draw(); };
    $("#nForm", app).onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        if (mode === "up") {
          await api.register(fd.get("name"), fd.get("office") || "", fd.get("email"), fd.get("password"));
        } else {
          await api.login(fd.get("email"), fd.get("password"));
        }
        await renderNotary(app);
      } catch (ex) { draw(ex.message); }
    };
  };
  draw();
}

/* ---------- vérification publique ---------- */

function renderVerify(app) {
  app.innerHTML = `
    <section class="page narrow">
      <h1 class="page-title">Vérifier une capsule</h1>
      <p class="page-sub">Sans connexion : engagement, budget restant et certificat d'effacement publics.</p>
      <form class="verify-form" id="verifyForm">
        <input name="id" placeholder="Identifiant de capsule (UUID)" required>
        <button class="btn btn-primary" type="submit">Vérifier</button>
      </form>
      <div id="verifyOut"></div>
    </section>`;
  $("#verifyForm", app).onsubmit = async (e) => {
    e.preventDefault();
    const cid = (new FormData(e.target).get("id") || "").trim();
    const out = $("#verifyOut", app);
    out.innerHTML = `<div class="loading"><div class="spinner"></div></div>`;
    try {
      const v = await OrpheeAPI.publicVerify(cid);
      let certHtml = "";
      if (v.erased) {
        try {
          const c = await OrpheeAPI.publicCertificate(cid);
          certHtml = `<div class="panel"><div class="panel-head"><h2>Certificat public</h2></div>
            <pre class="mono" style="font-size:0.75rem;overflow:auto;white-space:pre-wrap">${UI.esc(c.payload)}</pre></div>`;
        } catch (_) {}
      }
      out.innerHTML = `
        <div class="verify-result">
          <div class="verify-hero ${v.erased ? "ok" : "ko"}">
            <div class="verify-icon">${v.erased ? "✓" : "◎"}</div>
            <div>
              <h3>${v.erased ? "Effacement attesté" : "Capsule active"}</h3>
              <p>Statut ${UI.esc(v.status)} · ${v.queries_answered} réponse${v.queries_answered > 1 ? "s" : ""} · ${v.tokens_left}/${v.n_tokens} jeton${v.n_tokens > 1 ? "s" : ""}</p>
            </div>
          </div>
          <dl class="facts panel">
            <div><dt>Engagement</dt><dd class="mono">${UI.short(v.commitment, 20)}</dd></div>
            <div><dt>Racine</dt><dd class="mono">${UI.short(v.root, 20)}</dd></div>
          </dl>
          ${certHtml}
        </div>`;
    } catch (ex) {
      out.innerHTML = `<p class="banner banner-danger">${UI.esc(ex.message)}</p>`;
    }
  };
}

/* ---------- amorçage ---------- */

async function render() {
  const route = parseRoute();
  renderTopbar(route);
  const app = $("#app");
  try {
    if (route.page === "home") renderHome(app);
    else if (route.page === "auth") renderAuth(app);
    else if (route.page === "cabinet") await renderCabinet(app);
    else if (route.page === "client") await renderClient(app, route.id);
    else if (route.page === "verify") renderVerify(app);
    else if (route.page === "notary") await renderNotary(app);
    else renderHome(app);
  } catch (ex) {
    app.innerHTML = `<section class="page narrow"><p class="banner banner-danger">${UI.esc(ex.message || "Erreur")}</p></section>`;
  }
}

window.addEventListener("hashchange", render);
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", render);
} else {
  render();
}
