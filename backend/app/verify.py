# verify.py
# Checks the LLM's extracted findings against the real PDF text.
# The LLM can get page numbers wrong or change a passage, so we confirm it here.

import re
import unicodedata


NUMBER_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?%?(?![A-Za-z0-9])"
)


def clean(text):
    # Keep only lowercase letters and digits, so small differences
    # (line breaks, hyphens, fancy characters like "ﬁ") don't break the match
    text = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"[^a-z0-9]", "", text)


def words_of(text):
    # The set of lowercase words in a piece of text
    text = unicodedata.normalize("NFKC", text).lower()
    return set(re.findall(r"[a-z0-9]+", text))


def key_words(text):
    # The words that matter: longer than 3 letters, so "the", "of", "to" are skipped.
    # If a name is all short words (like "AUC"), keep them all.
    words = words_of(text)
    long_words = {w for w in words if len(w) > 3}
    return long_words or words


def number_tokens(text):
    # Keep complete numeric tokens so 5 does not match 50 or 0.05.
    return {
        token.replace(",", "")
        for token in NUMBER_PATTERN.findall(unicodedata.normalize("NFKC", text))
    }


def find_page(passage, llm_page, page_text):
    # Return the page the passage is really on (or None if it isn't found)
    if passage == "":
        return None

    # Check the page the LLM gave first
    if llm_page in page_text and passage in page_text[llm_page]:
        return llm_page

    # Otherwise search every page
    for number, text in page_text.items():
        if passage in text:
            return number

    return None


def verify_findings(findings, pages):
    # Cleaned text of every page, like {1: "...", 2: "..."}
    page_text = {}
    for p in pages:
        page_text[p["page"]] = clean(p["text"])

    # Gather every extracted item, the field its passage should mention,
    # and whether that field must match exactly (numbers) or just by its main words (names)
    items = []
    if isinstance(findings.get("research_task"), dict):
        items.append((findings["research_task"], "value", False))

    for key in ["datasets", "methods", "evaluation_metrics"]:
        for item in findings.get(key, []):
            items.append((item, "name", False))

    for item in findings.get("results", []):
        items.append((item, "value", True))

    found = 0
    named = 0
    corrected = 0

    for item, field, exact in items:
        passage = clean(item.get("passage", ""))
        llm_page = item.get("page")
        real_page = find_page(passage, llm_page, page_text)

        # Was the passage found in the PDF at all?
        item["passage_found"] = real_page is not None
        if real_page is not None:
            found += 1

            # Fix the page number if the LLM got it wrong (keep its answer too)
            if real_page != llm_page:
                corrected += 1
                item["page_llm"] = llm_page
                item["page"] = real_page

        # Does the passage mention the name (or value) it is supposed to support?
        thing_text = str(item.get(field, ""))
        
        if exact:
            # Numeric values must appear as complete tokens, not substrings.
            numbers = number_tokens(thing_text)
            mentioned = bool(numbers) and numbers <= number_tokens(item.get("passage", ""))

            # Preserve exact matching for non-numeric result values.
            if not numbers:
                thing = clean(thing_text)
                mentioned = thing != "" and thing in passage

        else:
            # Names only need their main words to show up in the passage.
            # startswith lets "encode" match "encode9" (a citation number stuck on) and "line" match "lines"
            words = key_words(thing_text)
            passage_words = words_of(item.get("passage", ""))
            mentioned = len(words) > 0 and all(
                any(p.startswith(w) for p in passage_words) for w in words
            )

        item["mentioned_in_passage"] = mentioned
        
        if mentioned:
            named += 1

    # Summary numbers (these are the "X of Y verified" for the video)
    return {
        "items_checked": len(items),
        "passage_found": found,
        "mentioned_in_passage": named,
        "pages_corrected": corrected,
    }
