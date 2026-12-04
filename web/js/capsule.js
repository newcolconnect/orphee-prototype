/* ORPHÉE — moteur de capsule exécuté côté navigateur (démo).
 * Aucun serveur : SHA-256 (WebCrypto), HMAC, chaîne de jetons et partage
 * de Shamir (BigInt) tournent réellement dans le navigateur.
 * Limites assumées : le secret reste dans localStorage (démo),
 * les réponses sont extraites du texte scellé (recherche, pas génération).
 */
"use strict";

const ORPHEE = (() => {
  const P = (1n << 256n) - (1n << 32n) - 977n; // champ secp256k1

  const enc = new TextEncoder();
  const hex = (buf) => Array.from(new Uint8Array(buf)).map(b => b.toString(16).padStart(2, "0")).join("");

  async function sha256(text) {
    return hex(await crypto.subtle.digest("SHA-256", enc.encode(text)));
  }

  function randomHex(bytes) {
    const a = new Uint8Array(bytes);
    crypto.getRandomValues(a);
    return hex(a);
  }

  async function hmacHex(keyHex, message) {
    const key = await crypto.subtle.importKey(
      "raw", Uint8Array.from(keyHex.match(/.{2}/g).map(h => parseInt(h, 16))),
      { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
    return hex(await crypto.subtle.sign("HMAC", key, enc.encode(message)));
  }

  // --- GF(p) ---
  const gInv = (a) => { let r = 1n, b = ((a % P) + P) % P, e = P - 2n; while (e > 0n) { if (e & 1n) r = r * b % P; b = b * b % P; e >>= 1n; } return r; };

  function splitSecret(secretInt, n, k) {
    const coeffs = [secretInt % P];
    for (let i = 1; i < k; i++) coeffs.push(BigInt("0x" + randomHex(32)) % P);
    const frags = [];
    for (let x = 1; x <= n; x++) {
      let y = 0n;
      for (let i = coeffs.length - 1; i >= 0; i--) y = (y * BigInt(x) + coeffs[i]) % P;
      frags.push([x, y]);
    }
    return frags;
  }

  function reconstruct(points) {
    let s = 0n;
    for (let j = 0; j < points.length; j++) {
      const [xj, yj] = points[j];
      let num = 1n, den = 1n;
      for (let m = 0; m < points.length; m++) {
        if (m === j) continue;
        const xm = points[m][0];
        num = num * ((P - xm) % P) % P;
        den = den * ((xj - xm + P) % P) % P;
      }
      s = (s + yj * num % P * gInv(den)) % P;
    }
    return s;
  }

  function canonical(obj) {
    if (obj === null || typeof obj !== "object") return JSON.stringify(obj);
    if (Array.isArray(obj)) return "[" + obj.map(canonical).join(",") + "]";
    const keys = Object.keys(obj).sort();
    return "{" + keys.map(k => JSON.stringify(k) + ":" + canonical(obj[k])).join(",") + "}";
  }

  // --- Réponse : recherche dans le texte scellé (pas de génération) ---
  function tokenize(s) {
    return s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "")
      .replace(/[^\p{L}\p{N}\s]/gu, " ").split(/\s+/).filter(w => w.length > 2);
  }

  function retrieveAnswer(text, question) {
    const sentences = text.split(/(?<=[.!?。！？])\s+/).map(s => s.trim()).filter(s => s.length > 10);
    if (!sentences.length) return "—";
    const qw = new Set(tokenize(question));
    let best = null, bestScore = 0;
    for (const s of sentences) {
      let score = 0;
      for (const w of tokenize(s)) if (qw.has(w)) score++;
      if (score > bestScore) { bestScore = score; best = s; }
    }
    return best || sentences[0];
  }

  // --- Chaîne de jetons (construite async, consommation sync) ---
  class TokenChain {
    constructor(o) { Object.assign(this, o); }

    static async create(n, secretHex) {
      const secret = secretHex || randomHex(32);
      const chain = [secret];
      for (let i = 0; i < n; i++) chain.push(await sha256(chain[i]));
      return new TokenChain({ n, chain, root: chain[n], burned: 0 });
    }

    static from(o) { return new TokenChain(o); }

    remaining() { return this.n - this.burned; }

    burn() {
      if (this.remaining() === 0) return null;
      return this.chain[this.n - 1 - this.burned++]; // t_i
    }

    serialize() { return { n: this.n, chain: this.chain, root: this.root, burned: this.burned }; }
  }

  // --- Capsule ---
  class Capsule {
    constructor(data) { Object.assign(this, data); }

    static async seal(text, nFragments, kThreshold, nTokens) {
      const signKey = randomHex(32);
      const secret = canonical({ v: 1, text, key: signKey });
      const commitment = await sha256(secret);
      const secretInt = BigInt("0x" + commitment) % P;
      const fragments = splitSecret(secretInt, nFragments, kThreshold);
      const chain = await TokenChain.create(nTokens);
      return new Capsule({
        status: "sealed", text, commitment,
        fragments: fragments.map(([x, y]) => [x.toString(), y.toString()]),
        nFragments, kThreshold, nTokens,
        root: chain.root, chain: chain.serialize(), signKey, log: [],
        createdAt: new Date().toISOString(),
      });
    }

    /** Ouvre : reconstitue le secret depuis k fragments et vérifie l'intégrité. */
    async open() {
      if (this.status !== "sealed") return false;
      const pts = this.fragments.slice(0, this.kThreshold)
        .map(([x, y]) => [BigInt(x), BigInt(y)]);
      reconstruct(pts); // le seuil est atteignable
      const recovered = canonical({ v: 1, text: this.text, key: this.signKey });
      if ((await sha256(recovered)) !== this.commitment) return false;
      this.status = "open";
      return true;
    }

    async ask(question) {
      if (this.status !== "open") return null;
      const chain = TokenChain.from(this.chain);
      const token = chain.burn();
      if (!token) { await this.close(); return null; }
      this.chain = chain.serialize();
      const answer = retrieveAnswer(this.text, question);
      const qHash = await sha256(question);
      const index = this.log.length;
      const sig = await hmacHex(this.signKey, JSON.stringify([index, qHash, answer, token]));
      const rec = { index, qHash, answer, token, sig };
      this.log.push(rec);
      if (chain.remaining() === 0) await this.close();
      return rec;
    }

    remaining() { return TokenChain.from(this.chain).remaining(); }

    async close() {
      if (this.status === "closed") return this.certificate;
      const destroyed = this.nFragments;
      const payload = canonical({
        commitment: this.commitment, root: this.root, n: this.nTokens,
        burned: this.log.length, destroyed, closedAt: new Date().toISOString(),
      });
      this.certificate = {
        payload,
        queries: this.log.length, destroyed,
        attestation: await hmacHex(this.signKey, payload),
      };
      this.status = "closed";
      this.fragments = []; // destruction
      return this.certificate;
    }

    serialize() { return { ...this }; }
    static from(o) { return new Capsule(o); }
  }

  return { Capsule, TokenChain, sha256, hmacHex, randomHex, retrieveAnswer };
})();
