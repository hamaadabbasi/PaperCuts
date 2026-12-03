# main.py
# Entry point for the PaperCuts backend.
# It creates the server and defines the endpoints the frontend will call.

import hashlib
import json
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.chat import answer_question
from app.extraction import extract_findings
from app.pdf_reader import extract_pages
from app.retrieval import chunk_pages, embed_chunks, search_chunks  # NEW
from app.rules import compare_results
from app.verify import verify_findings

# Create the app. Run it with: uvicorn app.main:app --reload
app = FastAPI(title = "PaperCuts API")

# Needed so the React app (running on a different port) can call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins = ["http://localhost:3000", "http://localhost:5173"],
    allow_methods = ["*"],
    allow_headers = ["*"]
)

# Folder where uploaded PDFs are saved (created if it does not exist yet)
UPLOAD_DIR = Path("data/uploads")
UPLOAD_DIR.mkdir(parents = True, exist_ok = True)

# Folder where extracted findings are saved, so we only pay for each paper once
FINDINGS_DIR = Path("data/findings")
FINDINGS_DIR.mkdir(parents = True, exist_ok = True)

# Uploaded papers stored in memory for now (lost on restart), will use MongoDB later
papers = {}


# ---------- Data shapes ----------

# What the frontend sends: a question and which papers to use
class ChatRequest(BaseModel):
    question: str
    paper_ids: list[str]


# What the frontend sends to compare two results: which paper, and which result in it
# (index is the position in the paper's results list, starting at 0)
class CompareRequest(BaseModel):
    paper_a: str
    index_a: int
    paper_b: str
    index_b: int


# Points to where an answer came from in a paper (for citations)
class SourceRef(BaseModel):
    paper_id: str
    page: int | None = None
    passage: str | None = None


# What we send back: answer, comparison label, reasons, and sources
class ChatResponse(BaseModel):
    answer: str
    comparison_status: str | None = None
    reasons: list[str] = []
    sources: list[SourceRef] = []


# ---------- Helpers ----------

def get_result(paper_id, index):
    # Find one extracted result in a paper, plus that paper's research task
    paper = papers.get(paper_id)

    if paper is None:
        raise HTTPException(status_code = 404, detail = f"Paper {paper_id} not found.")

    if "findings" not in paper:
        raise HTTPException(status_code = 400, detail = f"Run extract on paper {paper_id} first.")

    results = paper["findings"].get("results", [])

    # Negative numbers would count from the end of the list, so block those too
    if index < 0 or index >= len(results):
        raise HTTPException(status_code = 404, detail = f"Paper {paper_id} has no result at index {index}.")

    task = paper["findings"].get("research_task", {}).get("value", "not reported")
    return task, results[index]


def compare_pair(paper_a, index_a, paper_b, index_b):
    # Run the rule engine on one result from each paper
    task_a, result_a = get_result(paper_a, index_a)
    task_b, result_b = get_result(paper_b, index_b)

    comparison = compare_results(task_a, result_a, task_b, result_b)
    return result_a, result_b, comparison


# ---------- Endpoints ----------

@app.get("/health")
def health():
    # Just to check the server is up
    return {"status": "ok"}


@app.post("/api/papers/upload")
async def upload_paper(file: UploadFile = File(...)):
    # Only accept PDFs
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code = 400, detail = "Only PDF files are accepted.")

    # Make the ID from the file's contents, so the same PDF always gets the same ID
    contents = await file.read()
    paper_id = hashlib.sha256(contents).hexdigest()[:8]
    existing_paper = papers.get(paper_id)
    if existing_paper is not None:
        return {
            "id": paper_id,
            "filename": existing_paper["filename"],
            "num_pages": len(existing_paper["pages"]),
            "status": "uploaded",
        }

    save_path = UPLOAD_DIR / f"{paper_id}.pdf"
    save_path.write_bytes(contents)

    # Read the text page by page (fails if the file isn't a real PDF)
    try:
        pages = extract_pages(str(save_path))

    except Exception:
        save_path.unlink(missing_ok = True)
        raise HTTPException(status_code = 400, detail = "Could not read this PDF.")

    # Keep track of the paper (and its text) so we can use it later
    papers[paper_id] = {
        "id": paper_id,
        "filename": file.filename,
        "path": str(save_path),
        "pages": pages,
    }

    # Chunking and embedding happen when you call the index endpoint (see below)  # NEW
    return {
        "id": paper_id,
        "filename": file.filename,
        "num_pages": len(pages),
        "status": "uploaded",
    }


@app.get("/api/papers")
def list_papers():
    # Return the ID and filename of every uploaded paper
    return [{"id": p["id"], "filename": p["filename"]} for p in papers.values()]


@app.get("/api/papers/{paper_id}/text")
def get_paper_text(paper_id: str):
    # For testing: see the text the PDF reader pulled out, page by page
    paper = papers.get(paper_id)

    if paper is None:
        raise HTTPException(status_code = 404, detail = "Paper not found.")

    return {"id": paper_id, "pages": paper["pages"]}


@app.post("/api/papers/{paper_id}/extract")
def extract_paper(paper_id: str, force: bool = False):
    # Run the LLM extraction on one uploaded paper and save the findings
    paper = papers.get(paper_id)

    if paper is None:
        raise HTTPException(status_code = 404, detail = "Paper not found.")

    cache_file = FINDINGS_DIR / f"{paper_id}.json"

    # Use the saved result if we already paid for this paper (unless force = true)
    if cache_file.exists() and not force:
        findings = json.loads(cache_file.read_text(encoding = "utf-8"))

    else:

        try:
            findings = extract_findings(paper["pages"])

        except Exception as e:
            raise HTTPException(status_code = 500, detail = f"Extraction failed: {e}")

        cache_file.write_text(json.dumps(findings, indent = 2), encoding = "utf-8")

    # Check the findings against the real PDF text (also fixes page numbers)
    findings["verification"] = verify_findings(findings, paper["pages"])

    paper["findings"] = findings
    return findings


@app.get("/api/compare/results")
def compare_two_results(paper_a: str, index_a: int, paper_b: str, index_b: int):
    # For testing the rules: shows both full results and the comparison details
    result_a, result_b, comparison = compare_pair(paper_a, index_a, paper_b, index_b)

    return {
        "result_a": result_a,
        "result_b": result_b,
        "comparison": comparison,
    }


@app.delete("/api/papers/{paper_id}")
def delete_paper(paper_id: str):
    # Take the paper out of the list (None if the ID isn't found)
    paper = papers.pop(paper_id, None)

    if paper is None:
        raise HTTPException(status_code = 404, detail = "Paper not found.")

    # Delete the saved PDF too
    Path(paper["path"]).unlink(missing_ok = True)
    return {"deleted": paper_id}


# NEW: split the paper into chunks and turn each chunk into numbers (embeddings)
@app.post("/api/papers/{paper_id}/index")
def index_paper(paper_id: str):
    paper = papers.get(paper_id)

    if paper is None:
        raise HTTPException(status_code = 404, detail = "Paper not found.")

    chunks = chunk_pages(paper["pages"])

    if len(chunks) == 0:
        raise HTTPException(status_code = 400, detail = "No text found in this paper.")

    try:
        vectors = embed_chunks(chunks)

    except Exception as e:
        raise HTTPException(status_code = 500, detail = f"Embedding failed: {e}")

    # Keep the chunks and their numbers in memory next to the paper
    paper["chunks"] = chunks
    paper["vectors"] = vectors

    return {"id": paper_id, "num_chunks": len(chunks)}


# NEW: find the chunks that best match a question (for testing retrieval)
@app.get("/api/papers/{paper_id}/search")
def search_paper(paper_id: str, question: str, top_k: int = 5):
    paper = papers.get(paper_id)

    if paper is None:
        raise HTTPException(status_code = 404, detail = "Paper not found.")

    if "vectors" not in paper:
        raise HTTPException(status_code = 400, detail = "Run index on this paper first.")

    return search_chunks(question, paper["chunks"], paper["vectors"], top_k)


@app.post("/api/chat", response_model = ChatResponse)
def chat(req: ChatRequest):
    if len(req.paper_ids) == 0:
        raise HTTPException(status_code = 400, detail = "Pick at least one paper.")

    # Gather the papers the user picked (they must be uploaded and extracted first)
    papers_used = []
    
    for paper_id in req.paper_ids:
        paper = papers.get(paper_id)

        if paper is None:
            raise HTTPException(status_code = 404, detail = f"Paper {paper_id} not found.")

        if "findings" not in paper:
            raise HTTPException(status_code = 400, detail = f"Run extract on paper {paper_id} first.")

        papers_used.append(paper)

    try:
        result = answer_question(req.question, papers_used)

    except Exception as e:
        raise HTTPException(status_code = 500, detail = f"Could not answer: {e}")

    return ChatResponse(**result)


@app.post("/api/compare", response_model = ChatResponse)
def compare(req: CompareRequest):
    # What the frontend calls to compare two results (the rules decide, not the LLM)
    result_a, result_b, comparison = compare_pair(req.paper_a, req.index_a, req.paper_b, req.index_b)

    # A short plain-English summary of what was compared and what the rules decided
    label = comparison["label"].replace("_", " ")
    answer = (
        f"Comparing {result_a.get('value', 'not reported')} ({result_a.get('metric', 'metric not reported')}) "
        f"from paper {req.paper_a} with {result_b.get('value', 'not reported')} "
        f"({result_b.get('metric', 'metric not reported')}) from paper {req.paper_b}: {label}."
    )

    # Where each result came from, so the frontend can show the citations
    sources = [
        SourceRef(paper_id = req.paper_a, page = result_a.get("page"), passage = result_a.get("passage")),
        SourceRef(paper_id = req.paper_b, page = result_b.get("page"), passage = result_b.get("passage")),
    ]

    return ChatResponse(
        answer = answer,
        comparison_status = comparison["label"],
        reasons = comparison["reasons"],
        sources = sources,
    )
