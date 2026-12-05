/* ORPHÉE — client d'API (même origine). La session est un jeton opaque. */
"use strict";

const OrpheeAPI = (() => {
  const KEY_TOKEN = "orphee.token";
  const KEY_FIRM = "orphee.firm";

  let token = localStorage.getItem(KEY_TOKEN) || "";
  let firm = null;
  try { firm = JSON.parse(localStorage.getItem(KEY_FIRM) || "null"); } catch (_) { firm = null; }

  function setSession(tok, f) {
    token = tok || "";
    firm = f || null;
    if (token) localStorage.setItem(KEY_TOKEN, token);
    else localStorage.removeItem(KEY_TOKEN);
    if (firm) localStorage.setItem(KEY_FIRM, JSON.stringify(firm));
    else localStorage.removeItem(KEY_FIRM);
  }

  function clear() { setSession("", null); }
  function isLogged() { return Boolean(token); }
  function currentFirm() { return firm; }

  async function request(path, opts = {}) {
    const { method = "GET", body, auth = true } = opts;
    const headers = { Accept: "application/json" };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (auth && token) headers.Authorization = "Bearer " + token;

    let res;
    try {
      res = await fetch(path, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (_) {
      throw new Error("Serveur injoignable. Lancez « python launch.py ».");
    }

    const ct = res.headers.get("content-type") || "";
    const data = ct.includes("application/json") ? await res.json() : await res.text();

    if (res.status === 401 && auth) {
      clear();
      if (location.hash !== "#/connexion") location.hash = "#/connexion";
      throw new Error("Session expirée, reconnectez-vous.");
    }

    if (!res.ok) {
      let msg = "Erreur " + res.status;
      if (data && typeof data === "object") {
        if (typeof data.detail === "string") msg = data.detail;
        else if (Array.isArray(data.detail)) {
          msg = data.detail.map((d) => d.msg || JSON.stringify(d)).join(" · ");
        }
      }
      throw new Error(msg);
    }
    return data;
  }

  const q = (id) => encodeURIComponent(id);

  return {
    isLogged,
    firm: currentFirm,
    setSession,
    clear,

    health: () => request("/api/health", { auth: false }),

    register: (firmName, email, password) =>
      request("/api/auth/register", { method: "POST", body: { firm: firmName, email, password }, auth: false }),

    login: (email, password) =>
      request("/api/auth/login", { method: "POST", body: { email, password }, auth: false }),

    demo: () => request("/api/auth/demo", { method: "POST", auth: false }),

    logout: () => request("/api/auth/logout", { method: "POST" }),

    listClients: () => request("/api/clients"),

    getClient: (id) => request("/api/clients/" + q(id)),

    createClient: (name, lifeText, nTokens) =>
      request("/api/clients", {
        method: "POST",
        body: { name, life_text: lifeText, n_tokens: nTokens },
      }),

    deleteClient: (id) => request("/api/clients/" + q(id), { method: "DELETE" }),

    state: (id) => request("/api/clients/" + q(id) + "/capsule"),

    seal: (id, name, lifeText, nTokens) =>
      request("/api/clients/" + q(id) + "/seal", {
        method: "POST",
        body: { name, life_text: lifeText, n_tokens: nTokens },
      }),

    attest: (id, notary) =>
      request("/api/clients/" + q(id) + "/attest", {
        method: "POST",
        body: { notary, epoch: 1 },
      }),

    open: (id) => request("/api/clients/" + q(id) + "/open", { method: "POST" }),

    proofOfLife: (id) =>
      request("/api/clients/" + q(id) + "/proof-of-life", { method: "POST" }),

    ask: (id, question) =>
      request("/api/clients/" + q(id) + "/ask", { method: "POST", body: { question } }),

    close: (id) => request("/api/clients/" + q(id) + "/close", { method: "POST" }),

    certificate: (id) => request("/api/clients/" + q(id) + "/certificate"),

    audit: (id) => request("/api/clients/" + q(id) + "/audit"),

    publicVerify: (id) => request("/public/capsules/" + q(id), { auth: false }),

    publicCertificate: (id) =>
      request("/public/capsules/" + q(id) + "/certificate", { auth: false }),
  };
})();
