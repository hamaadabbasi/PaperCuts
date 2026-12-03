import re


def valid_numbers(values, count):
    # Keep only real evidence numbers the LLM returned as whole numbers.
    if not isinstance(values, list):
        return []

    good = []

    for value in values:
        if isinstance(value, bool):
            continue

        if isinstance(value, float) and not value.is_integer():
            continue

        try:
            number = int(value)

        except (TypeError, ValueError):
            continue

        if 1 <= number <= count and number not in good:
            good.append(number)

    return good


def rewrite_citations(answer, source_numbers):
    # Renumber supported evidence and remove numeric citations without a source.
    def replace(match):
        old_number = int(match.group(1))
        new_number = source_numbers.get(old_number)
        return f"[{new_number}]" if new_number is not None else ""

    return re.sub(r"\[(\d+)\]", replace, answer)
