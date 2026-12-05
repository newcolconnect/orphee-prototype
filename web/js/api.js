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

  /* --- portail notaire : jeton distinct de celui du cabinet --- */
  const KEY_NOTARY = "orphee.notarytoken";
  const KEY_NOTARY_ME = "orphee.notaryme";
  let notaryToken = localStorage.getItem(KEY_NOTARY) || "";

  function notaryStore(tok, me) {
    notaryToken = tok || "";
    if (tok) localStorage.setItem(KEY_NOTARY, tok);
    else localStorage.removeItem(KEY_NOTARY);
    if (me) localStorage.setItem(KEY_NOTARY_ME, JSON.stringify(me));
    else localStorage.removeItem(KEY_NOTARY_ME);
  }

  function notaryMe() {
    try { return JSON.parse(localStorage.getItem(KEY_NOTARY_ME) || "null"); } catch (_) { return null; }
  }

  async function notaryCall(path, opts = {}) {
    const { method = "GET", body } = opts;
    const headers = { Accept: "application/json" };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (notaryToken) headers.Authorization = "Bearer " + notaryToken;
    const res = await fetch(path, {
      method, headers, body: body === undefined ? undefined : JSON.stringify(body),
    });
    const ct = res.headers.get("content-type") || "";
    const data = ct.includes("application/json") ? await res.json() : await res.text();
    if (res.status === 401) { notaryStore("", null); }
    if (!res.ok) {
      let msg = "Erreur " + res.status;
      if (data && typeof data === "object" && typeof data.detail === "string") msg = data.detail;
      throw new Error(msg);
    }
    return data;
  }

  function notaryApi() {
    return {
      isLogged: () => Boolean(notaryToken),
      me: notaryMe,
      clear: () => notaryStore("", null),
      register: async (name, office, email, password) => {
        const r = await notaryCall("/api/notaries/register", {
          method: "POST", body: { name, office, email, password },
        });
        notaryStore(r.token, r);
        return r;
      },
      login: async (email, password) => {
        const r = await notaryCall("/api/notaries/login", { method: "POST", body: { email, password } });
        notaryStore(r.token, r);
        return r;
      },
      requests: () => notaryCall("/api/notaries/requests"),
      sign: (id) => notaryCall("/api/notaries/requests/" + q(id) + "/sign", { method: "POST" }),
      decline: (id) => notaryCall("/api/notaries/requests/" + q(id) + "/decline", { method: "POST" }),
    };
  }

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

    attest: (id, notaryEmail) =>
      request("/api/clients/" + q(id) + "/attestation-requests", {
        method: "POST",
        body: { notary_email: notaryEmail, epoch: 1 },
      }),

    attestationRequests: (id) =>
      request("/api/clients/" + q(id) + "/attestation-requests"),

    notary: notaryApi(),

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
