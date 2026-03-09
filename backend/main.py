import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import (
    FastAPI,
    Form,
    File,
    UploadFile,
    HTTPException,
    Query,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .agents.llm_agent import LlmAgent, LlmGenerationRequest
from .agents.tts_agent import TtsAgent
from .agents.image_agent import ImageAgent
from .utils.helpers import (
    ensure_tmp_dir,
    parse_formats_field,
    safe_parse_slides_json,
    extract_json_from_text,
    compute_slide_timestamps,
)
from .utils.video_gen import VideoGenerator
from .utils.infographic_gen import build_infographic_prompt


BASE_DIR = Path(__file__).resolve().parent
TMP_DIR = BASE_DIR.parent / "tmp"
ensure_tmp_dir(TMP_DIR)


app = FastAPI(title="Marketing Content Studio API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


llm_agent = LlmAgent()
tts_agent = TtsAgent(base_tmp_dir=TMP_DIR)
image_agent = ImageAgent(base_tmp_dir=TMP_DIR)


@app.get("/")
async def healthcheck() -> Dict[str, str]:
    return {"status": "ok", "service": "marketing-content-studio"}


@app.post("/generate")
async def generate_content(
    topic: str = Form(...),
    audience: str = Form(...),
    formats: str = Form(...),
    seed_paragraph: Optional[str] = Form(default=None),
    company_name: Optional[str] = Form(default=None),
    company_description: Optional[str] = Form(default=None),
    company_tone: Optional[str] = Form(default=None),
) -> Dict[str, Any]:
    try:
        requested_formats = parse_formats_field(formats)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not requested_formats:
        raise HTTPException(status_code=400, detail="At least one format must be requested.")

    brand_context_parts: List[str] = []
    if company_name:
        brand_context_parts.append(f"Brand: {company_name}.")
    if company_description:
        brand_context_parts.append(f"Brand overview: {company_description}.")
    if company_tone:
        brand_context_parts.append(f"Desired tone: {company_tone}.")
    brand_context = " ".join(brand_context_parts) if brand_context_parts else "Use a clear, confident professional tone."

    base_user_prompt = (
        f"Topic or campaign focus: {topic}\n"
        f"Target readers or viewers: {audience}.\n"
    )
    if seed_paragraph:
        base_user_prompt += f"\nAdditional context to weave into the content:\n{seed_paragraph}\n"

    content: Dict[str, str] = {}

    if "LinkedIn Post" in requested_formats:
        system = (
            "You are crafting a LinkedIn post for a professional audience. "
            "Write in a human, conversational style that encourages thoughtful engagement. "
            f"{brand_context} Focus on practical insight, not hype."
        )
        user = (
            base_user_prompt
            + "\nWrite a single LinkedIn post with:\n"
            "- A strong opening hook in the first line\n"
            "- Short paragraphs or bullet points\n"
            "- A clear takeaway or call to action\n"
            "Return the post as markdown."
        )
        result = await llm_agent.generate(LlmGenerationRequest(system_prompt=system, user_prompt=user))
        content["LinkedIn Post"] = result.text

    if "Reel Script" in requested_formats:
        system = (
            "You are scripting a short vertical video (Reel/Short). "
            "Keep the pacing tight and spoken language simple. "
            f"{brand_context} Aim for around 30–60 seconds of speech."
        )
        user = (
            base_user_prompt
            + "\nCreate a vertical video script that includes:\n"
            "- A hook in the first 1–2 sentences\n"
            "- A clear mini-story or argument in the middle\n"
            "- A concise closing line.\n"
            "Return plain text, suitable for a narrator to read."
        )
        result = await llm_agent.generate(LlmGenerationRequest(system_prompt=system, user_prompt=user))
        content["Reel Script"] = result.text

    if "POV Article" in requested_formats:
        system = (
            "You are writing a thought-leadership article from a first-person perspective. "
            f"{brand_context} Provide concrete observations and a clear point of view."
        )
        user = (
            base_user_prompt
            + "\nWrite a long-form article that:\n"
            "- Uses \"I\" statements and specific experiences or opinions\n"
            "- Organizes the narrative with headings and subheadings\n"
            "- Ends with a forward-looking or reflective conclusion.\n"
            "Return markdown-formatted text."
        )
        result = await llm_agent.generate(LlmGenerationRequest(system_prompt=system, user_prompt=user))
        content["POV Article"] = result.text

    return {
        "topic": topic,
        "audience": audience,
        "content": content,
    }


@app.post("/extract-slides")
async def extract_slides(
    topic: str = Form(...),
    script: str = Form(...),
    company_name: Optional[str] = Form(default=None),
    company_description: Optional[str] = Form(default=None),
    company_tone: Optional[str] = Form(default=None),
) -> Dict[str, Any]:
    brand_bits: List[str] = []
    if company_name:
        brand_bits.append(f"Brand name: {company_name}.")
    if company_description:
        brand_bits.append(f"Brand summary: {company_description}.")
    if company_tone:
        brand_bits.append(f"Preferred tone: {company_tone}.")
    brand_section = " ".join(brand_bits) if brand_bits else "Professional, energetic tone."

    system = (
        "You are breaking down a short vertical video script into a small sequence of slides. "
        "Each slide should represent one visual beat with its own short on-screen title and narration. "
        f"{brand_section} Keep the slide count between three and seven."
    )
    user = (
        f"Video topic: {topic}\n\n"
        "Full script:\n"
        f"{script}\n\n"
        "Return ONLY a JSON object of the form:\n"
        '{ "slides": [ { "title": "...", "duration": 4, "speech": "..." }, ... ] }\n'
        "Choose realistic durations in seconds for spoken narration."
    )

    raw = await llm_agent.generate(LlmGenerationRequest(system_prompt=system, user_prompt=user))
    json_str = extract_json_from_text(raw.text)
    if not json_str:
        raise HTTPException(status_code=500, detail="Could not parse JSON slides from model output.")

    try:
        payload = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail="Model returned invalid JSON.") from exc

    slides = safe_parse_slides_json(payload)
    slides_with_ts = compute_slide_timestamps(slides)

    return {"slides": slides_with_ts}


@app.post("/generate-speech")
async def generate_speech(
    text: str = Form(...),
) -> Dict[str, Any]:
    if not text.strip():
        raise HTTPException(status_code=400, detail="Text for TTS cannot be empty.")

    try:
        filename = await tts_agent.generate_speech_to_file(text=text)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"TTS generation failed: {exc}") from exc

    return {
        "filename": filename.name,
        "url": f"/download-audio?filename={filename.name}",
    }


@app.get("/download-audio")
async def download_audio(filename: str = Query(...)) -> FileResponse:
    file_path = TMP_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Audio file not found.")
    return FileResponse(path=file_path, media_type="audio/wav", filename=file_path.name)


@app.post("/compile-video-from-slides")
async def compile_video_from_slides(
    topic: str = Form(...),
    slides_json: str = Form(...),
    bg_images: Optional[List[UploadFile]] = File(default=None),
) -> Dict[str, Any]:
    try:
        slides_data = json.loads(slides_json)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="slides_json is not valid JSON.") from exc

    if not isinstance(slides_data, list):
        raise HTTPException(status_code=400, detail="slides_json must be a list of slide objects.")

    uploaded_images: Dict[str, Path] = {}
    if bg_images:
        for upload in bg_images:
            suffix = Path(upload.filename).suffix or ".png"
            safe_name = upload.filename.replace(" ", "_")
            dest = TMP_DIR / safe_name
            content = await upload.read()
            dest.write_bytes(content)
            uploaded_images[upload.filename] = dest

    processed_slides = []
    for idx, slide in enumerate(slides_data):
        if not isinstance(slide, dict):
            raise HTTPException(status_code=400, detail=f"Slide at index {idx} is not an object.")

        title = str(slide.get("title") or f"Slide {idx + 1}")
        speech = str(slide.get("speech") or title)

        audio_path: Optional[Path] = None
        if slide.get("audio_filename"):
            candidate = TMP_DIR / slide["audio_filename"]
            if candidate.exists():
                audio_path = candidate

        if audio_path is None:
            audio_filename = await tts_agent.generate_speech_to_file(text=speech)
            audio_path = audio_filename
            slide["audio_filename"] = audio_filename.name

        bg_color = slide.get("bg_color")
        bg_image_ref = slide.get("bg_image")
        bg_image_path: Optional[Path] = None
        if bg_image_ref:
            if bg_image_ref in uploaded_images:
                bg_image_path = uploaded_images[bg_image_ref]
            else:
                candidate = TMP_DIR / bg_image_ref
                if candidate.exists():
                    bg_image_path = candidate

        processed_slides.append(
            {
                "title": title,
                "speech": speech,
                "audio_path": str(audio_path),
                "bg_color": bg_color,
                "bg_image_path": str(bg_image_path) if bg_image_path else None,
            }
        )

    video_output_path = TMP_DIR / f"{topic.strip().replace(' ', '_')}_reel.mp4"
    generator = VideoGenerator(slides=processed_slides, output_path=video_output_path)

    try:
        video_filename = generator.build_video()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Video compilation failed: {exc}") from exc

    for slide, processed in zip(slides_data, processed_slides, strict=False):
        slide["audio_filename"] = Path(processed["audio_path"]).name

    return {
        "type": "video",
        "url": f"/download-reel?filename={video_filename.name}",
        "filename": video_filename.name,
        "slides": slides_data,
    }


@app.get("/download-reel")
async def download_reel(filename: str = Query(...)) -> FileResponse:
    file_path = TMP_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Video file not found.")
    return FileResponse(path=file_path, media_type="video/mp4", filename=file_path.name)


@app.post("/generate-infographic")
async def generate_infographic(
    topic: str = Form(...),
    audience: str = Form(...),
    content_type: str = Form(...),
    content: str = Form(...),
    company_name: Optional[str] = Form(default=None),
    company_description: Optional[str] = Form(default=None),
) -> Dict[str, Any]:
    if content_type not in {"linkedin", "reel"}:
        raise HTTPException(status_code=400, detail="content_type must be 'linkedin' or 'reel'.")

    prompt = build_infographic_prompt(
        topic=topic,
        audience=audience,
        content_type=content_type,
        content=content,
        company_name=company_name,
        company_description=company_description,
    )

    try:
        filename = await image_agent.generate_image(prompt)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Image generation failed: {exc}") from exc

    return {
        "url": f"/infographic?filename={filename.name}",
        "filename": filename.name,
    }


@app.get("/infographic")
async def get_infographic(filename: str = Query(...)) -> FileResponse:
    file_path = TMP_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Infographic not found.")
    return FileResponse(path=file_path, media_type="image/png", filename=file_path.name)


@app.post("/export")
async def export_docx(
    content_json: str = Form(...),
) -> JSONResponse:
    from docx import Document  # imported lazily to speed up cold start

    try:
        content_obj = json.loads(content_json)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="content_json is not valid JSON.") from exc

    document = Document()
    document.add_heading("Marketing Content Studio Export", level=0)

    topic = content_obj.get("topic") or "Untitled Topic"
    document.add_paragraph(f"Topic: {topic}")

    content_map: Dict[str, Any] = content_obj.get("content") or {}

    if "LinkedIn Post" in content_map:
        document.add_heading("LinkedIn Post", level=1)
        document.add_paragraph(content_map["LinkedIn Post"])

    if "Reel Script" in content_map:
        document.add_heading("Reel Script", level=1)
        document.add_paragraph(content_map["Reel Script"])

    if "POV Article" in content_map:
        document.add_heading("POV Article", level=1)
        document.add_paragraph(content_map["POV Article"])

    filename = TMP_DIR / f"{topic.strip().replace(' ', '_')}_suite.docx"
    document.save(filename)

    return JSONResponse(
        {
            "message": "Export successful",
            "file_path": str(filename),
        }
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=int(os.getenv("BACKEND_PORT", "8001")),
        reload=True,
    )

