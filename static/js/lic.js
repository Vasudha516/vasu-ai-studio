/* LIC Business Studio wizard. State lives on the server; this file renders it and never wipes unsaved edits. */
(function () {
  "use strict";
  document.addEventListener("DOMContentLoaded", () => {
    const { $, $$, h, req, post, toast } = window.Vasu;
    const root = $("#lic");
    if (!root) return;
    const base = "/api/lic/" + root.dataset.pid + "/";
    const FIELDS = ["title", "category", "language", "aspect", "duration_seconds", "voice_gender", "voice_speed", "topic", "audience", "tone",
      "source_material", "agent_name", "phone", "cta", "intro_text", "disclaimer", "transition"];
    let state = null, timer = null, filled = false;

    async function load() {
      try { state = await req(base + "state/"); } catch (e) { toast(e.message, "error"); return; }
      render();
      clearTimeout(timer);
      if (state.busy) timer = setTimeout(load, 3000);
    }

    function fillForm() {
      FIELDS.forEach((f) => { const el = $("#f-" + f); if (el && state[f] != null) el.value = state[f]; });
      $("#f-subtitles").checked = !!state.subtitles;
      filled = true;
    }
    function details() {
      const d = {};
      FIELDS.forEach((f) => { const el = $("#f-" + f); if (el) d[f] = el.value; });
      d.subtitles = $("#f-subtitles").checked;
      return d;
    }
    async function saveDetails(quiet) {
      state = await post(base + "save/", details());
      if (!quiet) toast("Saved", "ok");
    }
    function sceneData() {
      return $$(".scene", $("#scenes")).map((c) => ({
        id: Number(c.dataset.id), narration: $("[data-f=narration]", c).value, subtitle: $("[data-f=subtitle]", c).value, visual_prompt: $("[data-f=visual_prompt]", c).value,
      }));
    }
    async function saveScenes(extra) {
      state = await post(base + "scenes/", Object.assign({ scenes: sceneData() }, extra || {}));
      syncScenes(true);
    }

    function statusText(kind, st, err) {
      if (st === "queued") return kind + ": waiting…";
      if (st === "running") return kind + ": working…";
      if (st === "done") return kind + ": ready ✓";
      if (st === "failed") return kind + " failed: " + (err || "try again");
      return "";
    }

    function makeScene(s) {
      const card = h("article", { class: "card scene", id: "scene-" + s.id, "data-id": s.id },
        h("div", { class: "row", style: "justify-content:space-between" }, h("strong", { "data-role": "title" }), h("span", { class: "badge", "data-role": "badge" })),
        h("div", { class: "field" }, h("label", { text: "Narration (spoken)" }), h("textarea", { "data-f": "narration" })),
        h("div", { class: "field" }, h("label", { text: "Subtitle text" }), h("input", { type: "text", "data-f": "subtitle" })),
        h("div", { class: "field" }, h("label", { text: "Visual prompt (English, for the video AI)" }), h("textarea", { "data-f": "visual_prompt", style: "min-height:70px" })),
        h("div", { class: "review", "data-role": "notes" }),
        h("video", { "data-role": "clip", controls: true, playsinline: true, preload: "none", style: "display:none" }),
        h("audio", { "data-role": "audio", controls: true, style: "display:none" }),
        h("p", { class: "small muted", "data-role": "status" }),
        h("div", { class: "row" },
          h("button", { type: "button", class: "btn btn-sm", "data-act": "clip", text: "Generate video" }),
          h("button", { type: "button", class: "btn btn-sm", "data-act": "audio", text: "Generate voice" }),
          h("button", { type: "button", class: "btn btn-sm btn-danger", "data-act": "del", text: "Delete scene" })));
      $("[data-f=narration]", card).value = s.narration;
      $("[data-f=subtitle]", card).value = s.subtitle;
      $("[data-f=visual_prompt]", card).value = s.visual_prompt;
      card.addEventListener("click", async (e) => {
        const act = e.target.dataset && e.target.dataset.act; if (!act) return;
        try {
          if (act === "del") { if (!confirm("Delete this scene?")) return; await saveScenes({ delete_ids: [s.id] }); return; }
          await saveScenes();
          await post(base + "scene/" + s.id + "/" + act + "/");
          toast(act === "clip" ? "Video generation started" : "Voice generation started", "ok");
          load();
        } catch (err) { toast(err.message, "error"); }
      });
      return card;
    }

    function syncScenes(force) {
      const list = $("#scenes");
      const ids = new Set(state.scenes.map((s) => String(s.id)));
      $$(".scene", list).forEach((c) => { if (!ids.has(c.dataset.id)) c.remove(); });
      state.scenes.forEach((s, i) => {
        let card = $("#scene-" + s.id, list);
        if (!card) { card = makeScene(s); list.append(card); }
        if (force) { $("[data-f=narration]", card).value = s.narration; $("[data-f=subtitle]", card).value = s.subtitle; $("[data-f=visual_prompt]", card).value = s.visual_prompt; }
        $("[data-role=title]", card).textContent = "Scene " + (i + 1);
        const badge = $("[data-role=badge]", card);
        badge.textContent = s.needs_review ? "Needs review" : "OK"; badge.className = "badge " + (s.needs_review ? "bad" : "ok");
        $("[data-role=notes]", card).textContent = s.review_notes || "";
        const clip = $("[data-role=clip]", card), audio = $("[data-role=audio]", card);
        if (s.clip_url) { if (clip.getAttribute("src") !== s.clip_url) clip.src = s.clip_url; clip.style.display = "block"; } else { clip.removeAttribute("src"); clip.style.display = "none"; }
        if (s.audio_url) { if (audio.getAttribute("src") !== s.audio_url) audio.src = s.audio_url; audio.style.display = "block"; } else { audio.removeAttribute("src"); audio.style.display = "none"; }
        $("[data-role=status]", card).textContent = [statusText("Video", s.clip_status, s.clip_error), statusText("Voice", s.audio_status, s.audio_error), s.clip_demo ? "DEMO clip (simulated)" : ""].filter(Boolean).join("  ·  ");
      });
      $("#scenes-empty").style.display = state.scenes.length ? "none" : "block";
    }

    function render() {
      if (!filled) fillForm();
      const ph = $("#photo-preview"), lg = $("#logo-preview");
      ph.src = state.photo_url || ""; ph.style.display = state.photo_url ? "block" : "none";
      lg.src = state.logo_url || ""; lg.style.display = state.logo_url ? "block" : "none";
      $("#music-name").textContent = state.music_title ? "Music: " + state.music_title : "";
      const ss = $("#script-status");
      ss.textContent = { queued: "Waiting…", running: "Writing your script…", failed: state.script_error || "Script failed.", done: "" }[state.script_status] || "";
      $("#btn-script").disabled = ["queued", "running"].includes(state.script_status);
      syncScenes(false);
      const ms = $("#merge-status"), fin = $("#final");
      ms.textContent = { queued: "Waiting…", running: "Merging your video…", failed: state.merge_error || "Merge failed." }[state.merge_status] || "";
      $("#btn-merge").disabled = ["queued", "running"].includes(state.merge_status);
      fin.replaceChildren();
      if (state.final) {
        fin.append(h("div", { class: "player" }, state.final.is_demo ? h("span", { class: "badge demo tag", text: "DEMO - simulated" }) : null,
          h("video", { src: state.final.url, controls: true, playsinline: true, preload: "metadata" })),
          h("div", { class: "row", style: "margin-top:.8rem" }, h("a", { class: "btn btn-primary", href: state.final.download_url, text: "Download MP4" })));
      }
    }

    // ---- events
    $("#btn-save").addEventListener("click", () => saveDetails().catch((e) => toast(e.message, "error")));
    $("#btn-script").addEventListener("click", async () => {
      try {
        await saveDetails(true);
        if (state.scenes.length && !confirm("This replaces all current scenes with a new script. Continue?")) return;
        await post(base + "script/"); toast("Writing your script…", "ok"); load();
      } catch (e) { toast(e.message, "error"); }
    });
    $("#btn-save-scenes").addEventListener("click", () => saveScenes().then(() => toast("Scenes saved", "ok")).catch((e) => toast(e.message, "error")));
    $("#btn-add-scene").addEventListener("click", async () => {
      try { await saveScenes(); const s = sceneData(); s.push({ narration: "", subtitle: "", visual_prompt: "Professional setting, soft light" }); await post(base + "scenes/", { scenes: s }); load(); } catch (e) { toast(e.message, "error"); }
    });
    $("#btn-all").addEventListener("click", async () => {
      try {
        await saveScenes();
        const r = await post(base + "generate-all/");
        toast(r.message, r.stopped ? "error" : "ok"); load();
      } catch (e) { toast(e.message, "error"); }
    });
    $("#btn-merge").addEventListener("click", async () => {
      try { await saveDetails(true); await saveScenes(); await post(base + "merge/"); toast("Merging started", "ok"); load(); } catch (e) { toast(e.message, "error"); }
    });
    [["photo", "#up-photo", "#consent-photo"], ["logo", "#up-logo", "#consent-logo"], ["music", "#up-music", "#consent-music"]].forEach(([which, inp, con]) => {
      $(inp).addEventListener("change", async (e) => {
        const file = e.target.files[0]; if (!file) return;
        if (!$(con).checked) { toast("Please tick the permission box first.", "error"); e.target.value = ""; return; }
        const fd = new FormData(); fd.append("which", which); fd.append("file", file); fd.append("consent", "true");
        try { state = await req(base + "upload/", { method: "POST", body: fd }); render(); toast("Uploaded", "ok"); } catch (err) { toast(err.message, "error"); }
        e.target.value = "";
      });
    });
    load();
  });
})();
