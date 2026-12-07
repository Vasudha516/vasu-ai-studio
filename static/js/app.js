/* VASU AI STUDIO - shared front-end helpers. No API keys here: all AI calls happen on the server. */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

  function csrf() {
    const m = document.cookie.match(/csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : "";
  }
  async function req(url, opts = {}) {
    const o = Object.assign({ credentials: "same-origin" }, opts);
    o.headers = Object.assign({ "X-CSRFToken": csrf() }, opts.headers || {});
    const r = await fetch(url, o);
    let data = null;
    try { data = await r.json(); } catch (e) { /* not JSON */ }
    if (!r.ok) {
      let msg = (data && (data.error || data.detail)) || "";
      if (!msg) msg = r.status === 403 || r.status === 401 ? "Your session expired. Please refresh the page and log in again." : "Something went wrong (" + r.status + ").";
      throw new Error(msg);
    }
    return data;
  }
  const post = (url, obj) => req(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(obj || {}) });

  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "class") el.className = v; else if (k === "text") el.textContent = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v); else if (v !== false && v != null) el.setAttribute(k, v);
    }
    kids.flat().forEach((k) => k != null && el.append(k.nodeType ? k : document.createTextNode(k)));
    return el;
  }

  function toast(msg, type) {
    let wrap = $(".toast-wrap");
    if (!wrap) { wrap = h("div", { class: "toast-wrap", role: "status" }); document.body.append(wrap); }
    const t = h("div", { class: "toast " + (type || "") , text: msg });
    wrap.append(t);
    setTimeout(() => t.remove(), 6000);
  }

  /* ---- job polling ---- */
  function pollJob(id, onUpdate) {
    return new Promise((resolve, reject) => {
      const started = Date.now();
      const tick = async () => {
        try {
          const job = await req("/api/jobs/" + id + "/");
          if (onUpdate) onUpdate(job);
          if (job.status === "succeeded") return resolve(job);
          if (job.status === "failed") return reject(new Error(job.message || "Generation failed."));
          if (Date.now() - started > 40 * 60 * 1000) return reject(new Error("This is taking too long. Check My Creations later."));
        } catch (e) { return reject(e); }
        setTimeout(tick, 2000);
      };
      tick();
    });
  }

  /* ---- results ---- */
  function renderResult(box, r, job) {
    box.replaceChildren();
    if (!r) return;
    const demoTag = r.is_demo ? h("span", { class: "badge demo tag", text: "DEMO - simulated" }) : null;
    if (r.kind === "video") {
      box.append(h("div", { class: "player" }, demoTag, h("video", { src: r.url, controls: true, playsinline: true, preload: "metadata" })));
    } else if (r.kind === "image") {
      box.append(h("div", { class: "player" }, demoTag, h("img", { src: r.url, alt: r.title || "Generated image" })));
    } else if (r.kind === "audio") {
      box.append(h("div", { class: "card" }, r.is_demo ? h("p", { class: "small muted", text: "DEMO placeholder tone - not real speech." }) : null, h("audio", { src: r.url, controls: true, style: "width:100%" })));
    } else if (r.kind === "script") {
      renderScript(box, r);
    }
    const actions = h("div", { class: "row", style: "margin-top:.8rem" },
      h("a", { class: "btn btn-primary", href: r.download_url, text: "Download" }),
      r.kind === "image" ? h("a", { class: "btn", href: "/studio/photo-to-video/?asset=" + r.id, text: "Use as video reference" }) : null,
      h("a", { class: "btn", href: "/studio/my-creations/", text: "My Creations" }));
    box.append(actions);
  }

  function renderScript(box, r) {
    const data = r.data || {};
    const card = h("div", { class: "card" }, h("h2", { text: data.title || "Script" }));
    (data.review_notes || []).forEach((n) => card.append(h("div", { class: "notice warn", text: "Review: " + n })));
    (data.scenes || []).forEach((s, i) => {
      const dl = h("dl", { class: "script-scene" }, h("h3", { text: "Scene " + (i + 1) }),
        h("dt", { text: "Narration" }), h("dd", { text: s.narration }),
        h("dt", { text: "Subtitle" }), h("dd", { text: s.subtitle }));
      if (s.dialogue) dl.append(h("dt", { text: "Dialogue" }), h("dd", { text: s.dialogue }));
      dl.append(h("dt", { text: "Image prompt" }), h("dd", { text: s.image_prompt }), h("dt", { text: "Video prompt" }), h("dd", { text: s.video_prompt }));
      card.append(dl);
    });
    card.append(h("button", { class: "btn btn-sm", type: "button", text: "Copy all text", onclick: () => navigator.clipboard.writeText(r.text || "").then(() => toast("Copied", "ok")) }));
    box.append(card);
  }

  /* ---- form payload ---- */
  function collect(form) {
    const out = {};
    $$("[name]", form).forEach((el) => {
      if (el.disabled || el.type === "file" || el.type === "submit") return;
      let name = el.name, arr = name.endsWith("[]");
      if (arr) name = name.slice(0, -2);
      if (el.type === "checkbox") { out[name] = el.checked; return; }
      if (el.type === "radio" && !el.checked) return;
      if (arr) (out[name] = out[name] || []).push(el.value); else out[name] = el.value;
    });
    return out;
  }
  window.Vasu = { $, $$, h, req, post, toast, pollJob, renderResult, collect, collectors: {} };

  /* ---- generic job forms ---- */
  function initJobForms() {
    $$("form[data-job-endpoint]").forEach((form) => {
      const box = $("#gen-box"), bar = $("#gen-bar"), msg = $("#gen-msg"), result = $("#result");
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const btn = $("button[type=submit]", form);
        const payload = (window.Vasu.collectors[form.dataset.collect] || collect)(form);
        if (payload === null) return;
        btn.disabled = true; result.replaceChildren();
        if (box) { box.classList.add("show"); bar.style.width = "4%"; msg.textContent = "Sending your request…"; box.scrollIntoView({ behavior: "smooth", block: "center" }); }
        try {
          const { job_id } = await post(form.dataset.jobEndpoint, payload);
          const job = await pollJob(job_id, (j) => { if (box) { bar.style.width = Math.max(6, j.progress) + "%"; msg.textContent = j.message || j.status; } });
          if (box) box.classList.remove("show");
          renderResult(result, job.result, job);
          if (job.is_demo) toast("DEMO result: this is a simulation, not real AI output.");
        } catch (err) {
          if (box) box.classList.remove("show");
          result.replaceChildren(h("div", { class: "notice bad", text: err.message }));
        } finally { btn.disabled = false; }
      });
    });
  }

  /* ---- uploaders ---- */
  function addPreview(up, asset, localUrl) {
    const previews = $(".previews", up), multiple = up.dataset.multiple === "true";
    if (!multiple) { previews.replaceChildren(); $$("input[type=hidden]", up).forEach((i) => i.remove()); }
    const hid = h("input", { type: "hidden", name: up.dataset.target, value: asset.id });
    up.append(hid);
    const card = h("div", { class: "preview" }, h("img", { src: localUrl || asset.url, alt: "" }), h("span", { class: "st", text: "✓" }),
      h("button", { class: "rm", type: "button", "aria-label": "Remove", text: "×", onclick: () => { hid.remove(); card.remove(); } }));
    previews.append(card);
  }
  function initUploaders() {
    $$(".uploader").forEach((up) => {
      const input = $("input[type=file]", up), consent = $("input[name=consent]", up), previews = $(".previews", up);
      input.addEventListener("change", async () => {
        if (!consent.checked) { toast("Please tick the permission box first.", "error"); input.value = ""; return; }
        for (const file of Array.from(input.files)) {
          const local = URL.createObjectURL(file);
          const card = h("div", { class: "preview" }, h("img", { src: local, alt: "" }), h("span", { class: "st", text: "Uploading…" }));
          const fd = new FormData();
          fd.append("file", file); fd.append("consent", "true"); fd.append("kind", up.dataset.kind || "image");
          if (up.dataset.multiple !== "true") previews.replaceChildren();
          previews.append(card);
          try {
            const asset = await req(up.dataset.endpoint, { method: "POST", body: fd });
            card.remove(); addPreview(up, asset, local);
          } catch (err) { card.remove(); toast(err.message, "error"); }
        }
        input.value = "";
      });
    });
    (window.PRELOAD || []).forEach((a) => { const up = $(".uploader"); if (up) addPreview(up, a); });
  }

  /* ---- AI photo analysis + template filler ---- */
  function initAnalyze() {
    const btn = $("[data-analyze]"); if (!btn) return;
    btn.addEventListener("click", async () => {
      const first = $("input[name='asset_ids[]']"); const box = $("#suggestions");
      if (!first) { toast("Upload a photo first.", "error"); return; }
      btn.disabled = true; box.replaceChildren(h("p", { class: "muted", text: "Looking at your photo…" }));
      try {
        const res = await post("/api/analyze-image/", { asset_id: first.value });
        box.replaceChildren(h("p", { class: "small muted", text: res.description }));
        res.suggestions.forEach((s) => box.append(h("button", { type: "button", class: "chip", style: "margin:0 .4rem .4rem 0", title: s.reason, text: s.style,
          onclick: () => { $("textarea[name=prompt]").value = s.prompt; toast("Prompt filled. You can edit it before generating.", "ok"); } })));
        if (res.provider === "generic") box.append(h("p", { class: "small muted", text: "Generic suggestions (AI analysis is not configured)." }));
      } catch (e) { box.replaceChildren(h("div", { class: "notice bad", text: e.message })); }
      btn.disabled = false;
    });
  }
  function initTemplateSelect() {
    $$("select[data-fill-prompt]").forEach((sel) => sel.addEventListener("change", () => {
      const o = sel.selectedOptions[0]; if (!o || !o.dataset.prompt) return;
      $("textarea[name=prompt]").value = o.dataset.prompt;
      const a = $("select[name=aspect]"); if (a && o.dataset.aspect) a.value = o.dataset.aspect;
    }));
  }

  /* ---- misc ---- */
  function initRanges() { $$("input[type=range][data-out]").forEach((r) => { const o = $(r.dataset.out); const u = () => (o.textContent = Number(r.value).toFixed(2) + "x"); r.addEventListener("input", u); u(); }); }
  function initMenu() {
    const btn = $(".menu-btn"), sb = $(".sidebar"), sc = $(".scrim"); if (!btn) return;
    const toggle = (open) => { sb.classList.toggle("open", open); sc.classList.toggle("show", open); };
    btn.addEventListener("click", () => toggle(!sb.classList.contains("open"))); sc.addEventListener("click", () => toggle(false));
  }
  function initDelete() {
    $$("[data-delete-asset]").forEach((b) => b.addEventListener("click", async () => {
      if (!confirm("Delete this item permanently?")) return;
      try { await post("/api/assets/" + b.dataset.deleteAsset + "/delete/"); b.closest("[data-asset]").remove(); toast("Deleted", "ok"); } catch (e) { toast(e.message, "error"); }
    }));
  }

  /* ---- video editor ---- */
  function initEditor() {
    const tl = $("#timeline"); if (!tl) return;
    const empty = $("#timeline-empty");
    const sync = () => { empty.style.display = tl.children.length ? "none" : "block"; };
    $$("[data-add-clip]").forEach((b) => b.addEventListener("click", () => {
      const li = h("li", { "data-id": b.dataset.addClip }, h("span", { text: b.dataset.title }),
        h("input", { type: "text", placeholder: "Subtitle (optional)", "data-sub": "1", style: "max-width:40%" }),
        h("button", { type: "button", class: "btn btn-sm", text: "↑", "aria-label": "Move up", onclick: () => li.previousElementSibling && tl.insertBefore(li, li.previousElementSibling) }),
        h("button", { type: "button", class: "btn btn-sm", text: "↓", "aria-label": "Move down", onclick: () => li.nextElementSibling && tl.insertBefore(li.nextElementSibling, li) }),
        h("button", { type: "button", class: "btn btn-sm btn-danger", text: "✕", "aria-label": "Remove scene", onclick: () => { li.remove(); sync(); } }));
      tl.append(li); sync();
    }));
    window.Vasu.collectors.editor = (form) => {
      const items = $$("li", tl);
      if (!items.length) { toast("Add at least one clip to the timeline.", "error"); return null; }
      const subs = items.map((li) => $("[data-sub]", li).value.trim());
      const d = collect(form);
      return Object.assign(d, { clip_asset_ids: items.map((li) => li.dataset.id), subtitles: subs, voice_asset_id: d.voice_asset_id || null, music_asset_id: d.music_asset_id || null });
    };
    const music = $("#music-upload");
    if (music) music.addEventListener("change", async () => {
      if (!$("#music-consent").checked) { toast("Please confirm you have the rights to this audio.", "error"); music.value = ""; return; }
      const fd = new FormData(); fd.append("file", music.files[0]); fd.append("consent", "true");
      try { const a = await req("/api/upload-audio/", { method: "POST", body: fd });
        const sel = $("select[name=music_asset_id]"); sel.append(h("option", { value: a.id, text: a.title })); sel.value = a.id; toast("Music added", "ok");
      } catch (e) { toast(e.message, "error"); }
      music.value = "";
    });
    sync();
  }

  document.addEventListener("DOMContentLoaded", () => { initMenu(); initUploaders(); initAnalyze(); initTemplateSelect(); initRanges(); initDelete(); initEditor(); initJobForms(); });
})();
