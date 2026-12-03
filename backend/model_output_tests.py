import unittest

from app.model_output import parse_json_response


class Message:
    def __init__(self, content):
        self.content = content


class Choice:
    def __init__(self, content):
        self.message = Message(content)


class Response:
    def __init__(self, content):
        self.choices = [Choice(content)]


class ModelOutputTests(unittest.TestCase):
    def test_parses_an_object(self):
        self.assertEqual(parse_json_response(Response('{"answer":"ok"}')), {"answer": "ok"})

    def test_rejects_invalid_json(self):
        with self.assertRaisesRegex(ValueError, "OpenAI returned invalid JSON"):
            parse_json_response(Response("not json"))

    def test_rejects_non_object_json(self):
        with self.assertRaisesRegex(ValueError, "not an object"):
            parse_json_response(Response("[1, 2]"))

    def test_rejects_empty_content(self):
        with self.assertRaisesRegex(ValueError, "empty message content"):
            parse_json_response(Response("  "))


if __name__ == "__main__":
    unittest.main()
