# retrieval.py
# Cuts a paper into chunks, turns them into embeddings, and searches by meaning.
import numpy as np

CHUNK_WORDS = 200      # number of words in one chunk
OVERLAP_WORDS = 40     # words shared between neighboring chunks
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

model = None  # starts empty, we load it the first time we need it


def get_model():
    # loading the model is slow, so we only do it once and reuse it
    global model
    
    if model is None:
        
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("BAAI/bge-small-en-v1.5")

    return model


def chunk_pages(pages):
    # split every page into chunks of 200 words
    # chunks stay inside one page so each chunk has one page number to cite

    chunks = []
    step = CHUNK_WORDS - OVERLAP_WORDS  # how far we move forward each time

    for page in pages:
        words = page["text"].split()
        start = 0

        while start < len(words):
            piece = words[start : start + CHUNK_WORDS]
            text = " ".join(piece)
            chunks.append({"page": page["page"], "text": text})

            # if this chunk reached the end of the page, stop
            if start + CHUNK_WORDS >= len(words):
                break
            
            start = start + step

    return chunks


def embed_chunks(chunks):
    # turn each chunk's text into a list of numbers
    texts = []

    for chunk in chunks:
        texts.append(chunk["text"])
        
    return get_model().encode(texts, normalize_embeddings = True, batch_size = 32)


def search_chunks(question, chunks, vectors, top_k = 5):
    # turn the question into numbers the same way
    query_vector = get_model().encode(QUERY_PREFIX + question, normalize_embeddings = True)

    # score every chunk: higher score = closer in meaning to the question
    scored = []

    for i in range(len(chunks)):
        score = float(np.dot(vectors[i], query_vector))
        scored.append((score, i))

    # sort from best to worst and keep the top few
    scored.sort(reverse = True)
    results = []

    for score, i in scored[:top_k]:
        results.append({
            "page": chunks[i]["page"],
            "text": chunks[i]["text"],
            "score": round(score, 3),
        })
        
    return results