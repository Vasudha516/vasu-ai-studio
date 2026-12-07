# VASU AI STUDIO

An AI video creation web app built with Django.

* **Personal studio:** Photo to Video, Text to Video, Trending styles, AI Images, Talking Photo, Script Writer, Voice Studio, Video Editor, My Creations.
* **LIC Business Studio:** a 6-section wizard that turns a topic into a script, scenes, clips, Telugu/English voiceovers, subtitles, logo, intro/outro and a final MP4.
* **Admin:** Django admin plus an overview page at `/manage/`.

> VASU AI STUDIO is an independent tool. It is **not affiliated with LIC**.

---

## Read this first: what is real and what is not

| Feature | Demo mode (free) | Real AI mode |
|---|---|---|
| Sign up, login, uploads, library, editor, FFmpeg merging, subtitles, logo, music | **Real** | **Real** |
| Script writing, photo analysis | Real if `ANTHROPIC_API_KEY` is set (pay-per-use). Without it: a plain offline template, clearly labelled | Same |
| Video clips | **Simulated** from your own photo, with a visible "DEMO" banner | Real, via Replicate (**paid per video**) |
| Voice | Placeholder beep (not speech) | Azure AI Speech (official, free monthly allowance) or `edge-tts` (free, unofficial, testing only) |
| Images | Placeholder card | Pollinations (free, rate-limited) or Replicate (paid) |

* Nothing is ever shown as a successful AI result if it was simulated. Demo results carry a **DEMO** badge.
* **No provider can guarantee the same face in every scene.** The app sends your photo as a reference, but results vary by model.
* Trending templates are **hand-curated by an admin**. They are not live trend data.
* The app never invents policy names, returns or premiums. The script AI may only use the "approved facts" you paste in, and a checker flags numbers, guarantees, tax claims and plan names that are not in that text. **A human must still review every script.**

---

## Easiest path for a beginner on Android: deploy to Render

You need only a phone browser. No installs.

### 1. Put the code on GitHub
1. Create a free account at github.com.
2. Create a **new private repository** named `vasu-ai-studio`.
3. Upload the project files (the web "Add file → Upload files" button works; upload the unzipped contents).
   * Do **not** upload a `.env` file. Secrets go only into Render's settings.

### 2. Deploy on Render
1. Create an account at render.com and choose **New → Blueprint**, then connect the GitHub repo. Render reads `render.yaml`.
2. When asked, fill the secret values:
   * `ADMIN_USERNAME`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` (your admin login, created automatically)
   * `ANTHROPIC_API_KEY` (optional now; needed for AI script writing)
   * Leave `REPLICATE_API_TOKEN` and `AZURE_SPEECH_KEY` empty for now.
3. Wait for the build (about 5-10 minutes). Open the URL Render gives you.
4. Log in at `/admin/` with your admin account. After the first login, delete `ADMIN_PASSWORD` from Render's environment settings.

**Cost note:** the `render.yaml` uses a paid web plan (`starter`) because uploaded files need a persistent disk. Render's free web plan has no persistent disk and wipes uploads on every restart. To test for free, remove the `disk:` block and set `plan: free`; your uploads will then disappear on restart. The free database plan also expires after a period set by Render, so check their current terms.

### 3. First setup in the admin
Open `/admin/` and look at **Trending categories**, **Video templates**, **Announcements** and **Provider settings**. Starter data is created automatically.

### Optional: password-reset emails
By default reset emails are printed in the server log. To send real email, set `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` (see `.env.example`).

---

## Turning on Real AI mode (needs credit)

Set `AI_MODE=real` in Render's environment. Then, per feature:

1. **Scripts + photo analysis:** `ANTHROPIC_API_KEY` from console.anthropic.com (pay-per-use).
2. **Video:** create a Replicate account (replicate.com, add credit). Pick an **image-to-video** model and put its name in `REPLICATE_I2V_MODEL` (and `REPLICATE_T2V_MODEL`, `REPLICATE_AVATAR_MODEL` if wanted). Set `REPLICATE_API_TOKEN`.
   * Every model names its inputs differently. Open the model's page on Replicate and set `REPLICATE_I2V_IMAGE_FIELD`, `REPLICATE_I2V_PROMPT_FIELD`, `REPLICATE_ASPECT_FIELD`, `REPLICATE_DURATION_FIELD` and optional `REPLICATE_I2V_EXTRA` (JSON). **This part is untested against a live Replicate account**, because it needs your credit. Test with one short clip first.
   * A 6-minute LIC video has about 45 scenes. Each scene is a paid generation. Try a 30-second video first.
3. **Voice:** `AZURE_SPEECH_KEY` and `AZURE_SPEECH_REGION` (Azure AI Speech; Telugu voices `te-IN-ShrutiNeural` / `te-IN-MohanNeural`; check Microsoft's current free allowance and terms). Without a key, the app falls back to `edge-tts`, which is free but **unofficial and not recommended for commercial use**.
4. **Images:** works with free Pollinations by default (rate-limited; check their terms).

The **Settings** page in the app shows what is connected (never the keys). `DAILY_JOB_LIMIT` (default 30 per user per day) protects you from surprise bills.

---

## Run on a computer (optional)

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then set SECRET_KEY, keep DEBUG=True
python manage.py migrate
python manage.py seed_data
python manage.py createsuperuser
python manage.py runserver
```
FFmpeg must be installed (`ffmpeg -version`). For Telugu text on intro/subtitles, install a Telugu font (e.g. Noto Sans Telugu).

Jobs run in background threads by default, so no Redis is needed. For heavy use, set `CELERY_BROKER_URL` (Redis), `pip install celery redis`, and run `celery -A config worker -l info`.

## Tests

```bash
python manage.py test
```
Covers: homepage, signup/login/logout, uploads (size, type, fake images, consent), user data isolation (files, jobs, projects), demo job handling with real FFmpeg, honest failure in real mode without credentials, daily quota, script generation (mocked Anthropic), the claim checker, the full LIC workflow, and secret-leak checks.

## Project layout

```
config/          settings, urls, rate limiter, optional Celery
accounts/        signup, login (username or email), profile, password reset
studio/          dashboard pages, JSON API, secure uploads, private file serving
video_generator/ models, job runner, job handlers, admin, seed/management commands
lic_studio/      LIC projects/scenes, wizard API, claim checker
ai_services/     provider layer: llm.py (Anthropic), providers/, registry.py, FFmpeg media_tools.py
templates/ static/  frontend (dark violet theme, mobile-first)
```
**Swapping a provider:** edit `ai_services/registry.py` and add a class in `ai_services/providers/` with the same methods. Nothing else changes.

## Security notes
* API keys exist only in environment variables; they are never sent to the browser or stored in the database.
* Uploads: JPG/PNG only, size-limited, verified as real images, re-encoded (strips GPS/EXIF), consent required.
* User files are not publicly served. They are streamed only to their owner (other users get 404). Video seeking (HTTP Range) works on Android.
* CSRF on all forms and API calls, rate limiting on login/signup/uploads/jobs, HTTPS redirect and secure cookies in production.
* Temporary files are removed after every job.
* A job interrupted by a restart is marked failed on next start (`fail_stale_jobs`), so users can retry.
