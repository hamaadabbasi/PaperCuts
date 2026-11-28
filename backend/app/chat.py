# chat.py
# Answers a question about one or more papers using their extracted findings.
# The LLM picks the relevant results and writes the answer. The rule engine (not the LLM)
# decides whether two results can be compared.

import json

from app.extraction import client, MODEL
from app.rules import compare_results

CHAT_PROMPT = """You answer questions about research papers. Use ONLY the numbered evidence below.

Rules:
- Every claim must come from the evidence. Cite it with its number in square brackets, like [3].
- If the evidence does not answer the question, say so. Do not guess or add outside knowledge.
- Do NOT say whether two results are comparable or fair to compare. A separate rule checker decides that.
- If the question asks to compare two results, put the numbers of those two pieces of evidence in "compare" (exactly two). Otherwise leave "compare" empty.
- Keep the answer short and plain.
- Answer in one or two full sentences that name what the number is (for example the metric and the dataset).

Return JSON in exactly this shape:
{
  "answer": "your answer with citations like [1]",
  "compare": [],
  "cited": []
}
"cited" lists the numbers of every piece of evidence you used."""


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

            passage = str(result.get("passage", "")).replace("\n", " ")

            lines.append(
                f"[{number}] value: {result.get('value')} | metric: {result.get('metric')} "
                f"| dataset: {result.get('dataset')} | method: {result.get('method')} "
                f"| settings: {result.get('evaluation_settings')} | page: {result.get('page')}"
            )
            lines.append(f"    passage: {passage}")

        lines.append("")

    return entries, "\n".join(lines)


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


def answer_question(question, papers_used):
    entries, evidence = build_evidence(papers_used)

    if not entries:
        return {"answer": "These papers have no extracted results to answer from."}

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
        comparison = compare_results(first["task"], first["result"], second["task"], second["result"])

        status = comparison["label"]
        reasons = comparison["reasons"]
        answer += f"\n\nRule check: {status.replace('_', ' ')}."

        # Make sure both compared results show up as sources
        for number in compare:
            if number not in cited:
                cited.append(number)

    # Turn the cited numbers into sources (paper, page, passage)
    sources = []

    for number in cited:
        entry = entries[number - 1]
        page = entry["result"].get("page")
        sources.append({
            "paper_id": entry["paper"]["id"],
            "page": page if isinstance(page, int) else None,
            "passage": entry["result"].get("passage"),
        })

    return {
        "answer": answer,
        "comparison_status": status,
        "reasons": reasons,
        "sources": sources,
    }