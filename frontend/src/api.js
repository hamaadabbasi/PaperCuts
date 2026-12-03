
// Vite forwards /api and /health requests to FastAPI.
const BASE_URL = import.meta.env?.VITE_API_BASE_URL || "";

export function buildAskRequest(question, paperIds, mode, compareIndexes = [0, 0]) {
  if (mode === "compare") {
    if (paperIds.length < 2) {
      throw new Error("Comparison requires two papers.");
    }

    return {
      path: "/api/compare",
      body: {
        paper_a: paperIds[0],
        index_a: compareIndexes[0],
        paper_b: paperIds[1],
        index_b: compareIndexes[1],
      },
    };
  }

  return {
    path: "/api/chat",
    body: {
      question,
      paper_ids: paperIds,
    },
  };
}

async function request(path, options = {}) {
  const response = await fetch(`${BASE_URL}${path}`, options);

  const contentType = response.headers.get("content-type") || "";

  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const detail =
      typeof data === "object" && data !== null
        ? data.detail
        : data;

    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg || JSON.stringify(item)).join(", ")
      : typeof detail === "string"
        ? detail
        : `Request failed (${response.status})`;

    throw new Error(message);
  }

  return data;
}

export const api = {
  // Check if FastAPI is running
  health: () => request("/health"),

  // Get the uploaded research papers
  listPapers: () => request("/api/papers"),

  // Upload a PDF to the backend
  uploadPaper: (file) => {
    const form = new FormData();

    // Must match the FastAPI parameter named "file"
    form.append("file", file);

    return request("/api/papers/upload", {
      method: "POST",
      body: form,
    });
  },

  // Get research findings using the backend
  extractPaper: (id) =>
    request(`/api/papers/${encodeURIComponent(id)}/extract`, {
      method: "POST",
    }),

  // Delete a paper
  deletePaper: (id) =>
    request(`/api/papers/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),

  // Ask a question or request a comparison
  ask: (question, paperIds, mode, compareIndexes) => {
    const { path, body } = buildAskRequest(
      question,
      paperIds,
      mode,
      compareIndexes,
    );

    return request(path, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    });
  },
};
