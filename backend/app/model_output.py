import json


def parse_json_response(response):
    try:
        content = response.choices[0].message.content

    except (AttributeError, IndexError, TypeError) as error:
        raise ValueError("OpenAI returned no message content.") from error

    if not isinstance(content, str) or not content.strip():
        raise ValueError("OpenAI returned empty message content.")

    try:
        parsed = json.loads(content)

    except json.JSONDecodeError as error:
        raise ValueError("OpenAI returned invalid JSON.") from error

    if not isinstance(parsed, dict):
        raise ValueError("OpenAI returned JSON that was not an object.")

    return parsed
