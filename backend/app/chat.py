# chat.py
# Answers a question about one or more papers using their extracted findings
# and, when the paper has been indexed, short excerpts of the paper text.
# The LLM picks the relevant evidence. The rule engine (not the LLM) decides whether
# two results can be compared, and the final answer has to follow that decision.

import json
import re

from app.extraction import client, MODEL
from app.retrieval import search_chunks
from app.rules import compare_results

# How many text excerpts to pull from each paper for a question
EXCERPTS_PER_PAPER = 3

CHAT_PROMPT = """You answer questions about research papers. Use ONLY the numbered evidence below.

The evidence comes in two kinds:
- RESULT: a result extracted from a paper (value, metric, dataset, and so on).
- EXCERPT: a short piece of the paper's own text.

Rules:
- Every claim must come from the evidence. Cite it with its number in square brackets, like [3].
- If the evidence does not answer the question, say so. Do not guess or add outside knowledge.
- Do NOT say whether two results are comparable or fair to compare. A separate rule checker decides that.
- If the question asks to compare two results, put the numbers of those two RESULTS in "compare" (exactly two, and never an EXCERPT). Otherwise leave "compare" empty.
- Keep the answer short and plain.
- Answer in one or two full sentences that name what the number is (for example the metric and the dataset).

Return JSON in exactly this shape:
{
  "answer": "your answer with citations like [1]",
  "compare": [],
  "cited": []
}
"cited" lists the numbers of every piece of evidence you used."""

# Used for comparison questions, after the rule engine has already decided
FINAL_PROMPT = """You write the final answer to a question that compares two research results.
A rule checker has already decided whether the two results can be compared. You must follow its label.

Rules:
- Use ONLY the two results below. Cite them with their numbers in square brackets, like [3].
- Say what each value is (the metric, the dataset, and the method).
- If the label is "potentially comparable", you may say how the two values relate.
- If the label is "not directly comparable" or "not enough information", do NOT say that one result is better, worse, higher, or lower than the other. Report both values, then explain in plain words why they can't be directly ranked, using the reasons.
- Keep it to two or three short sentences.

Return JSON in exactly this shape:
{
  "answer": "your answer with citations like [1]"
}"""


def result_line(number, result):
    # One extracted result written as text for the LLM (two lines)
    passage = str(result.get("passage", "")).replace("\n", " ")

    return (
        f"[{number}] RESULT | value: {result.get('value')} | metric: {result.get('metric')} "
        f"| dataset: {result.get('dataset')} | method: {result.get('method')} "
        f"| settings: {result.get('evaluation_settings')} | page: {result.get('page')}\n"
        f"    passage: {passage}"
    )


def build_evidence(papers_used):
    # Number every extracted result so the LLM can point to them
    entries = []
    lines = []

    for paper in papers_used:
        findings = paper["findings"]
        task = findings.get("research_task", {}).get("value", "not reported")

        lines.append(f"PAPER {paper['id']}: {findings.get('title', 'untitled')}")
        lines.append(f"Research task: {task}")

        for result in findings.get("results", []):
            number = len(entries) + 1
            entries.append({"paper": paper, "task": task, "result": result})
            lines.append(result_line(number, result))

        lines.append("")

    return entries, "\n".join(lines)


def add_excerpts(question, papers_used, entries):
    # Search each indexed paper for text that matches the question.
    # Each excerpt gets the next evidence number. Excerpts have no result (result = None).
    lines = []

    for paper in papers_used:

        # Papers that were not indexed just have no excerpts
        if "vectors" not in paper:
            continue

        top_chunks = search_chunks(question, paper["chunks"], paper["vectors"], EXCERPTS_PER_PAPER)

        for chunk in top_chunks:
            number = len(entries) + 1
            entries.append({"paper": paper, "task": None, "result": None, "excerpt": chunk})

            lines.append(f"[{number}] EXCERPT | paper: {paper['id']} | page: {chunk['page']}")
            lines.append(f"    text: {chunk['text']}")

    if len(lines) == 0:
        return ""

    return "TEXT EXCERPTS:\n" + "\n".join(lines)


def valid_numbers(values, count):
    # Keep only real evidence numbers (the LLM can return text or numbers that don't exist)
    if not isinstance(values, list):
        return []

    good = []
    
    for value in values:

        try:
            number = int(value)
        
        except (TypeError, ValueError):
            continue

        if 1 <= number <= count and number not in good:
            good.append(number)

    return good


def write_final_answer(question, first_number, first, second_number, second, status, reasons):
    # Second LLM call: write the answer AFTER the rule engine decided,
    # so the label controls what the answer is allowed to say
    results_text = (
        result_line(first_number, first["result"]) + "\n"
        + result_line(second_number, second["result"])
    )

    if len(reasons) > 0:
        reason_text = "\n".join(reasons)
        
    else:
        reason_text = "none"

    response = client.chat.completions.create(
        model = MODEL,
        response_format = {"type": "json_object"},
        messages = [{
            "role": "user",
            "content": (
                FINAL_PROMPT
                + "\n\nRULE LABEL: " + status.replace("_", " ")
                + "\nREASONS:\n" + reason_text
                + "\n\nRESULTS:\n" + results_text
                + "\n\nQUESTION: " + question
            ),
        }],
    )
    reply = json.loads(response.choices[0].message.content)

    return str(reply.get("answer", ""))


def answer_question(question, papers_used):
    entries, evidence = build_evidence(papers_used)

    # Add text excerpts from the papers (only for papers that were indexed)
    excerpt_text = add_excerpts(question, papers_used, entries)
    evidence = evidence + "\n" + excerpt_text

    if not entries:
        return {"answer": "These papers have no extracted results or indexed text to answer from."}

    response = client.chat.completions.create(
        model = MODEL,
        response_format = {"type": "json_object"},
        messages = [{
            "role": "user",
            "content": CHAT_PROMPT + "\n\nEVIDENCE:\n" + evidence + "\n\nQUESTION: " + question,
        }],
    )
    reply = json.loads(response.choices[0].message.content)

    answer = str(reply.get("answer", ""))
    compare = valid_numbers(reply.get("compare", []), len(entries))
    cited = valid_numbers(reply.get("cited", []), len(entries))

    # If the LLM picked two results, the rule engine decides if they can be compared
    status = None
    reasons = []

    if len(compare) == 2:
        first = entries[compare[0] - 1]
        second = entries[compare[1] - 1]

        # The rules only work on extracted results, not on text excerpts
        if first["result"] is not None and second["result"] is not None:
            comparison = compare_results(first["task"], first["result"], second["task"], second["result"])

            status = comparison["label"]
            reasons = comparison["reasons"]

            # Throw away the first draft and write the answer again, now that the label is known
            answer = write_final_answer(question, compare[0], first, compare[1], second, status, reasons)
            answer += f"\n\nRule check: {status.replace('_', ' ')}."

            # The final answer only uses the two compared results, so those are the sources
            cited = list(compare)

    # Turn the cited numbers into sources (paper, page, passage)
    sources = []
    new_numbers = {}  # old evidence number -> its position in the sources list (1, 2, 3...)

    for number in cited:
        entry = entries[number - 1]

        if entry["result"] is None:
            # This one is a text excerpt
            page = entry["excerpt"]["page"]
            passage = entry["excerpt"]["text"]

        else:
            # This one is an extracted result
            page = entry["result"].get("page")
            passage = entry["result"].get("passage")

        sources.append({
            "paper_id": entry["paper"]["id"],
            "page": page if isinstance(page, int) else None,
            "passage": passage,
        })

        new_numbers[number] = len(sources)

    # The answer says things like [21], but the sources list starts at 1.
    # This swaps each [n] in the answer for that source's position in the list.
    def renumber(match):
        old_number = int(match.group(1))

        if old_number in new_numbers:
            return f"[{new_numbers[old_number]}]"

        return match.group(0)  # not a known number, leave it alone

    answer = re.sub(r"\[(\d+)\]", renumber, answer)

    return {
        "answer": answer,
        "comparison_status": status,
        "reasons": reasons,
        "sources": sources,
    }