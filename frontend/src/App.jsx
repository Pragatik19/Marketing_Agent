import React, { useEffect, useMemo, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  generateContent,
  extractSlides,
  generateSpeech,
  compileVideoFromSlides,
  generateInfographic,
  exportDocx,
  buildDownloadUrl,
} from "./services/api";
import { Toast } from "./components/Toast";
import "./index.css";

const FORMATS = ["LinkedIn Post", "Reel Script", "POV Article"];
const AUDIENCES = [
  "Marketing leaders",
  "Founders & CEOs",
  "Product managers",
  "Developers",
  "General professional audience",
];

function useTheme() {
  const [theme, setTheme] = useState(() => localStorage.getItem("theme") || "dark");

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("theme", theme);
  }, [theme]);

  const toggle = () => setTheme((t) => (t === "dark" ? "light" : "dark"));
  return { theme, toggle };
}

function wordCount(text) {
  if (!text) return 0;
  return text.trim().split(/\s+/).filter(Boolean).length;
}

export default function App() {
  const { theme, toggle } = useTheme();

  const [topic, setTopic] = useState("");
  const [audience, setAudience] = useState(AUDIENCES[0]);
  const [companyName, setCompanyName] = useState("");
  const [companyDescription, setCompanyDescription] = useState("");
  const [companyTone, setCompanyTone] = useState("");
  const [seedParagraph, setSeedParagraph] = useState("");
  const [selectedFormats, setSelectedFormats] = useState(["LinkedIn Post"]);

  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState(null);
  const [result, setResult] = useState(null);
  const [activeTab, setActiveTab] = useState("LinkedIn Post");

  const [slides, setSlides] = useState([]);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [bgImages, setBgImages] = useState([]);
  const [videoUrl, setVideoUrl] = useState("");
  const [videoFilename, setVideoFilename] = useState("");

  const [infographics, setInfographics] = useState({});

  const canGenerate = topic.trim() && selectedFormats.length > 0 && !loading;

  const brand = useMemo(
    () => ({
      company_name: companyName || undefined,
      company_description: companyDescription || undefined,
      company_tone: companyTone || undefined,
    }),
    [companyName, companyDescription, companyTone]
  );

  function toggleFormat(format) {
    setSelectedFormats((prev) =>
      prev.includes(format) ? prev.filter((f) => f !== format) : [...prev, format]
    );
  }

  async function handleGenerate(e) {
    e.preventDefault();
    if (!canGenerate) return;
    setLoading(true);
    try {
      const payload = {
        topic,
        audience,
        formats: selectedFormats,
        seed_paragraph: seedParagraph || undefined,
        company_name: companyName || undefined,
        company_description: companyDescription || undefined,
        company_tone: companyTone || undefined,
      };
      const data = await generateContent(payload);
      setResult(data);
      const firstTab = Object.keys(data.content)[0];
      if (firstTab) setActiveTab(firstTab);
      setToast({ type: "success", message: "Content suite generated." });
    } catch (err) {
      setToast({ type: "error", message: err.message || "Generation failed." });
    } finally {
      setLoading(false);
    }
  }

  function handleBackToEdit() {
    setResult(null);
    setVideoUrl("");
    setVideoFilename("");
    setSlides([]);
    setWizardOpen(false);
  }

  async function handleCopy(text) {
    try {
      await navigator.clipboard.writeText(text || "");
      setToast({ type: "success", message: "Copied to clipboard." });
    } catch {
      setToast({ type: "error", message: "Could not copy." });
    }
  }

  async function handleShareLinkedIn(text) {
    await handleCopy(text);
    window.open("https://www.linkedin.com/feed/", "_blank", "noreferrer");
  }

  async function handleExportWord() {
    if (!result) return;
    try {
      await exportDocx(result);
      setToast({ type: "success", message: "Word export created on backend." });
    } catch (err) {
      setToast({ type: "error", message: err.message || "Export failed." });
    }
  }

  async function handleGenerateInfographic(tabKey) {
    if (!result?.content?.[tabKey]) return;
    try {
      const resp = await generateInfographic({
        topic,
        audience,
        contentType: tabKey === "LinkedIn Post" ? "linkedin" : "reel",
        content: result.content[tabKey],
        brand,
      });
      setInfographics((prev) => ({
        ...prev,
        [tabKey]: buildDownloadUrl(resp.url),
      }));
      setToast({ type: "success", message: "Infographic created." });
    } catch (err) {
      setToast({ type: "error", message: err.message || "Infographic failed." });
    }
  }

  async function openVideoWizard() {
    if (!result?.content?.["Reel Script"]) return;
    setLoading(true);
    try {
      const resp = await extractSlides({
        topic,
        script: result.content["Reel Script"],
        brand,
      });
      setSlides(resp.slides || []);
      setWizardOpen(true);
    } catch (err) {
      setToast({ type: "error", message: err.message || "Slide extraction failed." });
    } finally {
      setLoading(false);
    }
  }

  function updateSlide(idx, field, value) {
    setSlides((prev) => prev.map((s, i) => (i === idx ? { ...s, [field]: value } : s)));
  }

  function setBgImage(idx, file) {
    setBgImages((prev) => {
      const copy = [...prev];
      copy[idx] = file;
      return copy;
    });
    updateSlide(idx, "bg_image", file?.name || "");
  }

  async function generateSlideAudio(idx) {
    const slide = slides[idx];
    const text = slide.speech || slide.title;
    try {
      const resp = await generateSpeech(text);
      updateSlide(idx, "audio_filename", resp.filename);
      updateSlide(idx, "audio_url", buildDownloadUrl(resp.url));
      setToast({ type: "success", message: "Audio generated." });
    } catch (err) {
      setToast({ type: "error", message: err.message || "Audio failed." });
    }
  }

  async function compileVideo() {
    setLoading(true);
    try {
      const payloadSlides = slides.map((s) => ({
        title: s.title,
        speech: s.speech,
        audio_filename: s.audio_filename,
        bg_color: s.bg_color,
        bg_image: s.bg_image,
      }));
      const resp = await compileVideoFromSlides({
        topic,
        slides: payloadSlides,
        bgImages: bgImages.filter(Boolean),
      });
      setVideoUrl(buildDownloadUrl(resp.url));
      setVideoFilename(resp.filename);
      setWizardOpen(false);
      setToast({ type: "success", message: "Video compiled." });
    } catch (err) {
      setToast({ type: "error", message: err.message || "Video failed." });
    } finally {
      setLoading(false);
    }
  }

  const activeContent = result?.content?.[activeTab] || "";

  return (
    <div className="app-root">
      <div className="background-orbit" />

      <header className="app-header">
        <div className="brand">
          <span className="brand-mark">◆</span>
          <div>
            <h1 className="brand-title">Marketing Content Studio</h1>
            <p className="brand-subtitle">
              One brief in, LinkedIn posts, reels, and POVs out.
            </p>
          </div>
        </div>
        <button className="theme-toggle" onClick={toggle}>
          {theme === "dark" ? "Light mode" : "Dark mode"}
        </button>
      </header>

      <main className="app-main">
        {!result && (
          <section className="panel">
            <form className="generator-form" onSubmit={handleGenerate}>
              <div className="panel-header">
                <h2>Create a content suite</h2>
                <p>Describe your topic once and get multiple formats back.</p>
              </div>

              <label className="field">
                <span>Topic or brief</span>
                <textarea
                  rows={4}
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="e.g. Launching our new AI-powered analytics feature..."
                />
                <span className="helper">{wordCount(topic)} words</span>
              </label>

              <div className="field-grid">
                <label className="field">
                  <span>Target audience</span>
                  <select value={audience} onChange={(e) => setAudience(e.target.value)}>
                    {AUDIENCES.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>Brand tone</span>
                  <input
                    value={companyTone}
                    onChange={(e) => setCompanyTone(e.target.value)}
                    placeholder="e.g. analytical, optimistic, no fluff"
                  />
                </label>
              </div>

              <div className="field-grid">
                <label className="field">
                  <span>Company / brand name</span>
                  <input
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                    placeholder="Optional"
                  />
                </label>
                <label className="field">
                  <span>Brand description</span>
                  <input
                    value={companyDescription}
                    onChange={(e) => setCompanyDescription(e.target.value)}
                    placeholder="Optional"
                  />
                </label>
              </div>

              <label className="field">
                <span>Seed paragraph / extra context</span>
                <textarea
                  rows={3}
                  value={seedParagraph}
                  onChange={(e) => setSeedParagraph(e.target.value)}
                  placeholder="Optional background you want reflected in all formats."
                />
              </label>

              <div className="field">
                <span>Formats</span>
                <div className="chip-row">
                  {FORMATS.map((format) => (
                    <button
                      key={format}
                      type="button"
                      className={
                        selectedFormats.includes(format) ? "chip chip-selected" : "chip"
                      }
                      onClick={() => toggleFormat(format)}
                    >
                      {format}
                    </button>
                  ))}
                </div>
              </div>

              <div className="actions-row">
                <button type="submit" className="primary-btn" disabled={!canGenerate}>
                  {loading ? "Generating..." : "Generate suite"}
                </button>
              </div>
            </form>
          </section>
        )}

        {result && (
          <section className="panel results-panel">
            <div className="panel-header">
              <h2>Generated content</h2>
              <p>Review, refine, and export your assets.</p>
            </div>

            <div className="tabs">
              {Object.keys(result.content).map((key) => (
                <button
                  key={key}
                  className={key === activeTab ? "tab active" : "tab"}
                  onClick={() => setActiveTab(key)}
                >
                  {key === "LinkedIn Post" && "in"}
                  {key === "Reel Script" && "▶"}
                  {key === "POV Article" && "✦"} {key}
                </button>
              ))}
            </div>

            <div className="tab-body">
              {(activeTab === "LinkedIn Post" || activeTab === "Reel Script") && (
                <>
                  {infographics[activeTab] && (
                    <div className="infographic-card">
                      <div className="infographic-badge">AI image</div>
                      <img
                        src={infographics[activeTab]}
                        alt="Generated infographic"
                        className="infographic-img"
                      />
                    </div>
                  )}
                  {!infographics[activeTab] && (
                    <button
                      type="button"
                      className="ghost-btn"
                      onClick={() => handleGenerateInfographic(activeTab)}
                    >
                      Generate infographic background
                    </button>
                  )}
                </>
              )}

              <div className="markdown-body">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {activeContent}
                </ReactMarkdown>
              </div>

              <div className="actions-row actions-row-secondary">
                <button type="button" className="ghost-btn" onClick={handleBackToEdit}>
                  Back to edit
                </button>
                <button
                  type="button"
                  className="ghost-btn"
                  onClick={() => handleCopy(activeContent)}
                >
                  Copy text
                </button>

                {activeTab === "LinkedIn Post" && (
                  <>
                    <button
                      type="button"
                      className="ghost-btn"
                      onClick={() => handleShareLinkedIn(activeContent)}
                    >
                      Share on LinkedIn
                    </button>
                    <button
                      type="button"
                      className="primary-btn"
                      onClick={handleExportWord}
                    >
                      Export Word doc
                    </button>
                  </>
                )}

                {activeTab === "Reel Script" && (
                  <>
                    {!videoUrl && (
                      <button
                        type="button"
                        className="primary-btn"
                        onClick={openVideoWizard}
                      >
                        Open video wizard
                      </button>
                    )}
                    {videoUrl && (
                      <>
                        <button
                          type="button"
                          className="ghost-btn"
                          onClick={() => setWizardOpen(true)}
                        >
                          Edit slides &amp; rebuild
                        </button>
                        <a
                          href={videoUrl}
                          download={videoFilename || "reel.mp4"}
                          className="primary-btn"
                        >
                          Download video
                        </a>
                      </>
                    )}
                  </>
                )}
              </div>

              {activeTab === "Reel Script" && videoUrl && (
                <div className="video-wrapper">
                  <video src={videoUrl} controls className="reel-video" />
                </div>
              )}
            </div>
          </section>
        )}
      </main>

      {wizardOpen && (
        <div className="wizard-overlay">
          <div className="wizard-backdrop" onClick={() => setWizardOpen(false)} />
          <div className="wizard-card">
            <div className="wizard-header">
              <h3>Video production wizard</h3>
              <p>Tune each slide and compile a polished reel.</p>
              <button
                className="wizard-close"
                onClick={() => setWizardOpen(false)}
                aria-label="Close"
              >
                ×
              </button>
            </div>

            <div className="wizard-body">
              {slides.map((slide, index) => (
                <div key={index} className="slide-editor">
                  <div className="slide-header">
                    <span className="pill">Slide {index + 1}</span>
                    <span className="timestamp">
                      starts at{" "}
                      {slide.timestamp != null ? slide.timestamp.toFixed(1) : "0.0"}s
                    </span>
                  </div>
                  <label className="field">
                    <span>On-screen title</span>
                    <input
                      value={slide.title || ""}
                      onChange={(e) => updateSlide(index, "title", e.target.value)}
                    />
                  </label>
                  <label className="field">
                    <span>Speech script</span>
                    <textarea
                      rows={3}
                      value={slide.speech || ""}
                      onChange={(e) => updateSlide(index, "speech", e.target.value)}
                    />
                  </label>
                  <div className="field-grid">
                    <label className="field">
                      <span>Background color</span>
                      <input
                        type="color"
                        value={slide.bg_color || "#0f172a"}
                        onChange={(e) => updateSlide(index, "bg_color", e.target.value)}
                      />
                    </label>
                    <label className="field">
                      <span>Background image</span>
                      <input
                        type="file"
                        accept="image/*"
                        onChange={(e) =>
                          setBgImage(index, e.target.files?.[0] || null)
                        }
                      />
                    </label>
                  </div>
                  <div className="slide-audio-row">
                    <button
                      type="button"
                      className="ghost-btn"
                      onClick={() => generateSlideAudio(index)}
                    >
                      Generate &amp; preview audio
                    </button>
                    {slide.audio_url && (
                      <audio
                        src={slide.audio_url}
                        controls
                        className="audio-preview"
                      />
                    )}
                  </div>
                </div>
              ))}
            </div>

            <div className="wizard-footer">
              <button
                type="button"
                className="ghost-btn"
                onClick={() => setWizardOpen(false)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="primary-btn"
                onClick={compileVideo}
                disabled={loading}
              >
                {loading ? "Compiling..." : "Compile final video"}
              </button>
            </div>
          </div>
        </div>
      )}

      <Toast toast={toast} onDismiss={() => setToast(null)} />
    </div>
  );
}

