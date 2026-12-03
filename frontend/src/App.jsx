import { useEffect, useState } from "react";
import { api } from "./api";

export default function App() {
  const [papers, setPapers] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState("chat");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [connected, setConnected] = useState(false);

  // Get uploaded papers when the page loads
  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const [health, result] = await Promise.all([
          api.health(),
          api.listPapers(),
        ]);

        if (!active) return;

        const list = Array.isArray(result)
          ? result
          : result.papers || [];

        setConnected(health.status === "ok");
        setPapers(list);
        setSelectedIds(list.map((paper) => paper.id));
      } catch (err) {
        if (active) {
          setError(`Backend connection failed: ${err.message}`);
        }
      }
    }

    load();

    return () => {
      active = false;
    };
  }, []);

  // Upload PDFs to FastAPI
  async function uploadFiles(event) {
    const files = Array.from(event.target.files || []);

    if (files.length === 0) return;

    setError("");
    setNotice("");
    setBusy("Uploading PDFs...");

    try {
      for (const file of files) {
        if (!file.name.toLowerCase().endsWith(".pdf")) {
          throw new Error("Only PDF files are supported.");
        }

        const uploaded = await api.uploadPaper(file);

        setPapers((old) => [
          ...old.filter((p) => p.id !== uploaded.id),
          uploaded,
        ]);

        setSelectedIds((old) => [
          ...new Set([...old, uploaded.id]),
        ]);
      }

      setNotice(
        "Upload complete. You can now extract findings or ask a question."
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
      event.target.value = "";
    }
  }

  // Ask backend to extract findings from a PDF
  async function extract(id) {
    setBusy("Extracting findings...");
    setError("");
    setNotice("");

    try {
      const findings = await api.extractPaper(id);
      const count = findings.results?.length ?? 0;

      setNotice(
        `Extraction finished: ${count} reported results found.`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  // Delete a PDF
  async function removePaper(id) {
    setBusy("Removing paper...");
    setError("");

    try {
      await api.deletePaper(id);

      setPapers((old) =>
        old.filter((paper) => paper.id !== id)
      );

      setSelectedIds((old) =>
        old.filter((selected) => selected !== id)
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  // Choose which PDFs to include in a question
  function togglePaper(id) {
    setSelectedIds((old) =>
      old.includes(id)
        ? old.filter((value) => value !== id)
        : [...old, id]
    );
  }

  // Send questions and comparisons to FastAPI
  async function sendQuestion(event) {
    event.preventDefault();

    const prompt = question.trim();

    if (!prompt || busy) return;

    if (selectedIds.length < (mode === "compare" ? 2 : 1)) {
      setError(
        mode === "compare"
          ? "Select at least two papers."
          : "Select a paper first."
      );
      return;
    }

    setError("");
    setNotice("");
    setQuestion("");

    setMessages((old) => [
      ...old,
      {
        role: "user",
        text: prompt,
        reasons: [],
        sources: [],
      },
    ]);

    setBusy("Waiting for backend response...");

    try {
      const response = await api.ask(
        prompt,
        selectedIds,
        mode
      );

      setMessages((old) => [
        ...old,
        {
          role: "assistant",
          text: response.answer || "No answer was returned.",
          status: response.comparison_status,
          reasons: response.reasons || [],
          sources: response.sources || [],
        },
      ]);
    } catch (err) {
      setError(err.message);
      setQuestion(prompt);
    } finally {
      setBusy("");
    }
  }

  // Show filename instead of paper ID in citations
  function paperName(id) {
    return (
      papers.find((p) => p.id === id)?.filename || id
    );
  }

  return (
    <div className="app">

      {/* PDF sidebar */}
      <aside className="sidebar">
        <h1 className="brand">
          <img src={`${import.meta.env.BASE_URL}papercuts.svg`} alt="" width="36" height="36" />
          PaperCuts
        </h1>

        <p className="subtitle">
          Research Paper Assistant
        </p>

        <p
          className={
            connected ? "connection online" : "connection"
          }
        >
          {connected
            ? "● Backend connected"
            : "● Backend not connected"}
        </p>

        <label
          className={`upload-button ${busy ? "disabled" : ""}`}
        >
          + Upload PDFs

          <input
            type="file"
            accept=".pdf,application/pdf"
            multiple
            onChange={uploadFiles}
            disabled={Boolean(busy)}
            hidden
          />
        </label>

        <h2>Uploaded papers ({papers.length})</h2>

        {papers.length === 0 ? (
          <p className="muted">
            No PDFs uploaded yet.
          </p>
        ) : (
          <div className="paper-list">
            {papers.map((paper) => (
              <div className="paper" key={paper.id}>

                <label className="paper-name">
                  <input
                    type="checkbox"
                    checked={selectedIds.includes(paper.id)}
                    onChange={() => togglePaper(paper.id)}
                  />

                  <span title={paper.filename}>
                    {paper.filename}
                  </span>
                </label>

                <div className="paper-actions">
                  <button
                    disabled={Boolean(busy)}
                    onClick={() => extract(paper.id)}
                  >
                    Extract
                  </button>

                  <button
                    disabled={Boolean(busy)}
                    onClick={() => removePaper(paper.id)}
                  >
                    Remove
                  </button>
                </div>

              </div>
            ))}
          </div>
        )}

        <p className="hint">
          Select the papers you want the chatbot to use.
        </p>
      </aside>

      {/* Main chat section */}
      <main className="main">

        <header className="header">
          <h2>PaperCuts Research Assistant</h2>
          <p>
            Ask questions and compare findings across papers.
          </p>
        </header>

        {error && (
          <div className="alert error" role="alert">
            {error}
          </div>
        )}

        {notice && (
          <div className="alert success">
            {notice}
          </div>
        )}

        <section className="messages">

          {messages.length === 0 && (
            <div className="welcome">
              <h2>Welcome to PaperCuts</h2>

              <p>
                Upload PDFs, select papers, then ask about
                methods, datasets, or results.
              </p>
            </div>
          )}

          {messages.map((message, index) => (
            <article
              className={`message ${message.role}`}
              key={index}
            >
              <strong>
                {message.role === "user"
                  ? "You"
                  : "PaperCuts"}
              </strong>

              <p className="answer">
                {message.text}
              </p>

              {message.status && (
                <p className="status">
                  Comparison:{" "}
                  {message.status.replaceAll("_", " ")}
                </p>
              )}

              {message.reasons.length > 0 && (
                <ul>
                  {message.reasons.map((reason, i) => (
                    <li key={i}>{reason}</li>
                  ))}
                </ul>
              )}

              {message.sources.length > 0 && (
                <div className="sources">
                  <strong>Sources</strong>

                  {message.sources.map((source, i) => (
                    <div className="source" key={i}>
                      <b>
                        [{i + 1}]{" "}
                        {paperName(source.paper_id)}
                      </b>

                      {source.page != null && (
                        <span>
                          {" "}— page {source.page}
                        </span>
                      )}

                      {source.passage && (
                        <p>{source.passage}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}

            </article>
          ))}

          {busy === "Waiting for backend response..." && (
            <p className="muted">
              Generating response...
            </p>
          )}

        </section>

        {/* Message input */}
        <form className="composer" onSubmit={sendQuestion}>

          <div className="mode-row">

            <label>
              <input
                type="radio"
                name="mode"
                checked={mode === "chat"}
                onChange={() => setMode("chat")}
              />
              Ask
            </label>

            <label>
              <input
                type="radio"
                name="mode"
                checked={mode === "compare"}
                onChange={() => setMode("compare")}
              />
              Compare
            </label>

            <span>
              {selectedIds.length} paper(s) selected
            </span>

          </div>

          <div className="input-row">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a question about your papers..."
            />

            <button
              type="submit"
              disabled={Boolean(busy) || !question.trim()}
            >
              Send
            </button>
          </div>

          {busy && (
            <p className="muted">{busy}</p>
          )}

        </form>
      </main>
    </div>
  );
}
