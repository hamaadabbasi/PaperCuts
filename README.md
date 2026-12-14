# PaperCuts

CMSC 412 - Group 7

## About

PaperCuts is a neurosymbolic research assistant that allows users to upload research papers, ask questions, and compare findings. We combine retrieval-augmented generation (RAG) with symbolic rules to determine whether results from different papers can be fairly compared. Responses include citations to the original papers.

## Setup and Installation

Requirements:
- Python
- Node.js
- Git
- LLM API key

### Backend

```bash
git clone https://github.com/hamaadabbasi/PaperCuts.git
cd PaperCuts/backend
python -m venv .venv
```

Activate the virtual environment on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

For Linux or macOS:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file in the backend directory with the API key and model configuration.

Start the backend:

```bash
python -m uvicorn app.main:app --reload
```

### Frontend

Open another terminal from the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open the URL provided in the terminal. Both the frontend and backend must be running.

## How to Use

1. Upload research papers in PDF format.
2. Wait for the papers to finish processing.
3. Ask questions about the papers and their findings.
4. Compare results across papers.
5. Review the citations provided in the responses.

Example question:

> Can the findings from these two papers be directly compared?

## System Architecture

```mermaid
flowchart TD
    A[React Frontend] --> B[FastAPI Backend]
    B --> C[PDF Processing]
    C --> D[RAG Pipeline]
    C --> E[Structured Extraction]
    D --> F[Chat]
    E --> F
    F --> G[Symbolic Rule Engine]
    F --> H[Response with Citations]
    G --> H
```

## Backend

We use PyMuPDF to extract text and page numbers from uploaded PDFs. The text is divided into 200-word chunks with a 40-word overlap.

The BGE-small-en-v1.5 embedding model converts these chunks into vectors. Cosine similarity is used to retrieve relevant passages based on the user's question.

Our extraction prompt instructs the LLM to identify tasks, datasets, methods, metrics, results, and evaluation settings. The information is returned in JSON format with supporting passages and page numbers.

We also verify extracted passages and numerical values against the original PDF to reduce incorrect information.

## Symbolic Reasoning

Our rule engine checks four main properties when comparing research findings:

- Research task
- Dataset
- Evaluation metric
- Evaluation settings

There are three possible outcomes:

- **Not directly comparable:** At least one known mismatch exists.
- **Not enough information:** Required information is missing.
- **Potentially comparable:** All four properties match.

These rules help prevent the LLM from making unsupported comparisons between research findings.

## Frontend

The frontend was built using React and is based on our initial Figma design from Milestone 2. Users can upload papers, ask questions, compare findings, and view supporting citations through the interface.

## Evaluation

Our preliminary testing included findings from the Transformer, Luong attention, and Vision Transformer papers.

| Test | Result |
| --- | --- |
| Constructed rule cases | 11/17 correct |
| Real-paper comparisons | 19/24 correct |
| ViT passage verification | 169/207 verified |

We also added regression tests for API requests, numerical verification, citation handling, and model responses.

Our original evaluation plan included retrieval accuracy, extraction accuracy, citation verification, and comparisons between different LLMs.

## Related Work

During our proposal, we looked at existing research assistants and research involving RAG and neurosymbolic AI.

- [Anara](https://anara.com)
- [Elicit](https://elicit.com)
- Lewis et al. (2020), Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.
- Saxena and Gaur (2026), Neurosymbolic Retrievers for Retrieval-Augmented Generation.

Our main focus was on determining whether research findings could be fairly compared.

## Limitations and Future Work

- Implementing a knowledge graph using NetworkX.
- Moving from in-memory retrieval to persistent vector storage.
- Improving extraction from tables and figures.
- Improving dataset and metric matching.
- Further evaluating retrieval and response accuracy.

## Team Contributions

- **Amir Momoh:** Backend development, retrieval, extraction, symbolic reasoning, and testing.
- **Hader Hamayun:** Frontend design, Figma mockup, and frontend implementation.
- **Hamaad Abbasi:** Project documentation, repository setup, and coordination.
- **Saim Siddique:** API integration fixes, numerical verification, citation handling, response validation, regression tests, documentation, and demo preparation.

## LLM Use Statement

Claude and ChatGPT were used during different stages of the project to assist with documentation, debugging, and architecture diagrams. Grammarly was also used for proofreading.

Saim used ChatGPT to assist with debugging code changes, refining documentation, and preparing demonstration materials.
