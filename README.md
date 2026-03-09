# Marketing Content Studio

A small full‑stack studio that generates a marketing content suite (LinkedIn post, short vertical video script, POV article) and helps you turn scripts into simple slideshow‑style reels, plus exports everything to a Word document.

> All prompts, code, and wording in this project are written from scratch and are intended as a clean implementation you can wire to real AI providers.

---

## Project layout

- `backend/` – FastAPI service exposing the content, slide, TTS, image, video, and export endpoints.
- `frontend/` – React + Vite single‑page app with the “Content Studio” UI.
- `tmp/` – Created on demand; used by the backend for audio, video, image, and Word exports.
- `requirements.txt` – Python dependencies for the backend.

---

## Backend

### Setup

1. Create and activate a virtual environment (optional but recommended):

   ```bash
   cd backend/..
   python -m venv .venv
   source .venv/bin/activate  # macOS / Linux
   # .venv\Scripts\activate   # Windows PowerShell
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. (Optional) Configure environment variables for future real integrations:

   - `LLM_API_KEY` / `LLM_MODEL_NAME` – for a real text model.
   - `TTS_API_KEY` / `TTS_PROVIDER` – for real text‑to‑speech.
   - `IMAGE_API_KEY` / `IMAGE_PROVIDER` – for real image generation.
   - `BACKEND_PORT` – override default port `8001`.

   The current code uses stub implementations when keys are missing, so you can run everything locally without credentials.

### Run the API

From the project root:

```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8001
```

The main routes:

- `GET /` – health check.
- `POST /generate` – generate LinkedIn post / Reel script / POV article.
- `POST /extract-slides` – turn a Reel script into 3–7 slide objects with timestamps.
- `POST /generate-speech` – stub TTS that writes WAV files under `tmp/`.
- `GET /download-audio?filename=...` – serve generated WAV.
- `POST /compile-video-from-slides` – assemble a vertical slideshow video (moviepy).
- `GET /download-reel?filename=...` – serve generated MP4.
- `POST /generate-infographic` – create a placeholder PNG (or future AI image) for LinkedIn/Reel.
- `GET /infographic?filename=...` – serve generated PNG.
- `POST /export` – export all content to a `.docx` file in `tmp/`.

All file I/O is scoped to the `tmp/` directory, which is created automatically.

---

## Frontend

The frontend is a Vite + React single‑page app located in `frontend/`.

### Setup

```bash
cd frontend
npm install
```

Create a `.env` file in `frontend/` if you want to change the backend URL:

```bash
VITE_BACKEND_URL=http://localhost:8001
```

### Run the dev server

```bash
npm run dev
```

By default Vite serves on `http://localhost:5173`. The app will:

- Let you describe a topic, audience, and optional brand info.
- Choose one or more formats to generate.
- Render results with markdown styling.
- Open a video wizard for Reel scripts (slide editing, background choices, TTS preview, compile).
- Trigger infographic image generation and Word export via the backend.

---

## Wiring real AI providers

The following modules act as abstraction points:

- `backend/agents/llm_agent.py` – implement `LlmAgent.generate` with your LLM client.
- `backend/agents/tts_agent.py` – implement `TtsAgent.generate_speech_to_file` with your TTS service.
- `backend/agents/image_agent.py` – implement `ImageAgent.generate_image` with your image generator.

Each one already reads generic environment variables so they can be adapted to OpenAI, Anthropic, Gemini, etc. without changing endpoint code.

---

## Notes

- This project is meant as a starting point; feel free to adapt the UI, prompts, and layout to your branding.
- Stubs keep everything functional without external keys, but for production use you should plug in real providers and add authentication, rate limiting, and persistence as needed.

