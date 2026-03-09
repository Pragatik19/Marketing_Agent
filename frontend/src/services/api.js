const BASE_URL = import.meta.env.VITE_BACKEND_URL || "http://localhost:8001";

async function handleResponse(res) {
  if (!res.ok) {
    let message = `Request failed with status ${res.status}`;
    try {
      const data = await res.json();
      if (data?.detail) message = data.detail;
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return res.json();
}

export async function generateContent(payload) {
  const form = new FormData();
  form.set("topic", payload.topic);
  form.set("audience", payload.audience);
  form.set("formats", JSON.stringify(payload.formats));
  if (payload.seed_paragraph) form.set("seed_paragraph", payload.seed_paragraph);
  if (payload.company_name) form.set("company_name", payload.company_name);
  if (payload.company_description) form.set("company_description", payload.company_description);
  if (payload.company_tone) form.set("company_tone", payload.company_tone);

  const res = await fetch(`${BASE_URL}/generate`, {
    method: "POST",
    body: form,
  });
  return handleResponse(res);
}

export async function extractSlides({ topic, script, brand }) {
  const form = new FormData();
  form.set("topic", topic);
  form.set("script", script);
  if (brand?.company_name) form.set("company_name", brand.company_name);
  if (brand?.company_description) form.set("company_description", brand.company_description);
  if (brand?.company_tone) form.set("company_tone", brand.company_tone);

  const res = await fetch(`${BASE_URL}/extract-slides`, {
    method: "POST",
    body: form,
  });
  return handleResponse(res);
}

export async function generateSpeech(text) {
  const form = new FormData();
  form.set("text", text);
  const res = await fetch(`${BASE_URL}/generate-speech`, {
    method: "POST",
    body: form,
  });
  return handleResponse(res);
}

export async function compileVideoFromSlides({ topic, slides, bgImages }) {
  const form = new FormData();
  form.set("topic", topic);
  form.set("slides_json", JSON.stringify(slides));
  if (bgImages && bgImages.length) {
    bgImages.forEach((file) => {
      form.append("bg_images", file);
    });
  }
  const res = await fetch(`${BASE_URL}/compile-video-from-slides`, {
    method: "POST",
    body: form,
  });
  return handleResponse(res);
}

export async function generateInfographic({ topic, audience, contentType, content, brand }) {
  const form = new FormData();
  form.set("topic", topic);
  form.set("audience", audience);
  form.set("content_type", contentType);
  form.set("content", content);
  if (brand?.company_name) form.set("company_name", brand.company_name);
  if (brand?.company_description) form.set("company_description", brand.company_description);

  const res = await fetch(`${BASE_URL}/generate-infographic`, {
    method: "POST",
    body: form,
  });
  return handleResponse(res);
}

export async function exportDocx(contentObj) {
  const form = new FormData();
  form.set("content_json", JSON.stringify(contentObj));
  const res = await fetch(`${BASE_URL}/export`, {
    method: "POST",
    body: form,
  });
  return handleResponse(res);
}

export function buildDownloadUrl(relativeUrl) {
  if (relativeUrl.startsWith("http")) return relativeUrl;
  return `${BASE_URL}${relativeUrl}`;
}

