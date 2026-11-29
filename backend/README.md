# PaperCuts Backend

FastAPI backend for PaperCuts. You upload research papers (PDF), it pulls out the results each paper reports, checks them against the paper text, and lets you ask questions about one or more papers. It can also compare results from two papers and say whether they can fairly be compared. The comparison uses plain Python rules, no LLM.

Nothing in the code or prompts is tied to one field, so it works on any kind of paper.

## Setup

From the `backend` folder:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Set `OPENAI_API_KEY` in your environment. The model defaults to `gpt-4o-mini`. Set `OPENAI_MODEL` to change it (we tested with `gpt-5`).

## Run

```
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs to try every endpoint.

## How a paper goes through

1. **Upload** the PDF and get a `paper_id`.
2. **Extract** the reported results with the LLM (task, dataset, metric, metric definition, evaluation settings, and the passage each came from). Cached unless you pass `force`.
3. **Verify** happens inside extract. It checks the passage is really in the paper, the value is in that passage, and fixes page numbers.
4. **Index** splits the text into 200-word chunks (40 overlap, never across pages) and embeds them with `BAAI/bge-small-en-v1.5`.
5. **Chat** answers a question from the extracted results and the retrieved excerpts, with numbered citations. When it compares results, the answer has to follow the rule engine's label.
6. **Compare** runs the rule engine on one result from each of two papers.

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Check the server is up |
| POST | `/api/papers/upload` | Upload a PDF, returns `paper_id` |
| GET | `/api/papers` | List uploaded papers |
| GET | `/api/papers/{paper_id}/text` | Text read from the PDF |
| POST | `/api/papers/{paper_id}/extract` | Extract and verify results |
| POST | `/api/papers/{paper_id}/index` | Chunk and embed the paper |
| GET | `/api/papers/{paper_id}/search` | Search one paper's chunks |
| DELETE | `/api/papers/{paper_id}` | Remove a paper |
| POST | `/api/chat` | Ask a question about one or more papers |
| POST | `/api/compare` | Compare one result from each of two papers |
| GET | `/api/compare/results` | See `/docs` |

`/api/compare` takes `paper_a`, `index_a`, `paper_b`, `index_b`. The index picks which extracted result to use from each paper. Request and response shapes for everything are in `/docs`.

## Rule engine

`app/rules.py` runs four checks on a pair of results: task, dataset, metric, and evaluation settings. Each check says match, mismatch, or unknown. Then:

- `not_directly_comparable`: at least one check found a real mismatch
- `not_enough_information`: no mismatch, but at least one check couldn't tell
- `potentially_comparable`: all four matched (this does not say which result is better)

It is careful on purpose. If the wording differs and it can't tell, it says so instead of guessing.

## Things to know

- Saving any file restarts the server and clears the papers (they live in memory). Upload, extract, and index again.
- Index a paper before using chat on it, or chat has no excerpts to use.

## Files

| File | What it does |
|---|---|
| `app/main.py` | The app and all endpoints |
| `app/pdf_reader.py` | Reads the PDF text page by page |
| `app/extraction.py` | Asks the LLM for the reported results |
| `app/verify.py` | Checks the results against the paper text |
| `app/retrieval.py` | Chunking, embeddings, search |
| `app/chat.py` | Builds the evidence and writes the answer |
| `app/rules.py` | The rule engine |
| `rule_tests.py` | Tests for the rule engine |

## Tests

```
python rule_tests.py
```

Three sets: quick sanity cases, made-up messy-wording cases, and real pairs from our extractions of the Transformer, Luong, and Vision Transformer papers. Right now it passes 11 of 17 on the made-up sets and 19 of 24 on the real pairs. Every miss is the engine saying "can't tell" where we expected a stronger label.

## Known limitations

- `KNOWN_DATASETS` is empty, so two different dataset names (like English-German vs English-French) come back as "can't tell".
- Settings that mean the same thing but are worded differently also come back as "can't tell".
- The extractor sometimes drops the language pair from dataset names, pulls too many rows from big tables, and writes whole sentences as the task.
- Verification is weaker on tables. Rows split across lines lower the passage match, and values with units (like "20.7 BLEU") don't match the text.
- PDF math symbols can come through as noise.
- A comparison makes two LLM calls, so it is slow with gpt-5.

## Not built yet

- MongoDB Atlas Vector Search (papers and indexes are in memory for now)
- NetworkX knowledge graph
