# PaperCuts

PaperCuts is a research assistant for the part of paper reading that usually takes the most careful judgment: deciding whether two reported results can actually be compared.

A higher score does not automatically mean a better method. The papers may use different datasets, metrics, tasks, or evaluation settings. PaperCuts makes those details visible, supports answers with passages from the original papers, and explains why a comparison is reasonable—or why it is not.

## What it does

- Accepts research papers as PDFs.
- Extracts tasks, datasets, methods, metrics, reported values, and evaluation details.
- Checks extracted passages against the paper text and corrects page references when needed.
- Retrieves relevant passages when a user asks a question.
- Compares two results with four explicit checks: task, dataset, metric, and evaluation settings.
- Returns citations so answers can be traced back to the source paper.

The comparison engine deliberately uses three labels:

- **Potentially comparable** — all four checks match.
- **Not directly comparable** — at least one known mismatch exists.
- **Not enough information** — the papers do not report enough to make a careful decision.

That last category matters. PaperCuts is designed to say “we cannot tell yet” instead of quietly treating missing information as a match.

## How it works

The project combines retrieval with symbolic reasoning. FastAPI receives the uploaded PDFs and coordinates the pipeline. PyMuPDF reads the papers page by page, an embedding model helps retrieve relevant passages, and an OpenAI model produces structured findings and concise answers. The comparison itself is handled by Python rules rather than left entirely to the model.

There are two complementary paths through the paper:

1. **Evidence retrieval** keeps excerpts of the original text available for questions and citations.
2. **Structured findings** turn the paper into fields such as dataset, method, metric, result, and evaluation setting so the rules can compare like with like.

The current backend keeps papers and indexes in memory while the project is being developed. A persistent database, vector search, and a fuller knowledge graph are planned extensions of the same design.

## Run it locally

### Backend

From the `backend` directory:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Set `OPENAI_API_KEY` in your environment or in an untracked `.env` file. The default model is `gpt-4o-mini`; set `OPENAI_MODEL` if you want to use another OpenAI model.

Start the API:

```powershell
uvicorn app.main:app --reload
```

The interactive API documentation is available at `http://127.0.0.1:8000/docs`.

### Frontend

The frontend integration is under `frontend`. The React interface is still being assembled, but its API layer is already set up for the FastAPI server. Vite forwards `/api` and `/health` requests to `http://127.0.0.1:8000` during local development.

## Main endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Check that the API is running |
| `POST` | `/api/papers/upload` | Upload a PDF |
| `POST` | `/api/papers/{paper_id}/extract` | Extract and verify findings |
| `POST` | `/api/papers/{paper_id}/index` | Build the retrieval index |
| `POST` | `/api/chat` | Ask a question about selected papers |
| `POST` | `/api/compare` | Compare one result from each of two papers |
| `DELETE` | `/api/papers/{paper_id}` | Remove an uploaded paper |

## Tests

From `backend`:

```powershell
python rule_tests.py
python verify_tests.py
python citation_tests.py
python model_output_tests.py
python compare_endpoint_tests.py
```

The tests cover the comparison rules, numeric verification, citation filtering, OpenAI response parsing, and the comparison endpoint’s error handling.

## Project status

PaperCuts is an active milestone project. The core upload, extraction, verification, retrieval, chat, and rule-based comparison paths are in place. The next steps are broader evaluation on a selected group of related papers, improving table extraction, measuring retrieval and citation accuracy, and deciding which persistence and graph components belong in the final version.

## Team

PaperCuts is a Team 7 project for CMSC 412. The team is building the backend, frontend, comparison rules, and evaluation plan together. The original project direction was shaped by work on retrieval-augmented generation and neurosymbolic reasoning: retrieved text keeps answers grounded, while explicit rules make comparison decisions easier to inspect.
