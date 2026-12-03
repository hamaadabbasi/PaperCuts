import assert from "node:assert/strict";
import test from "node:test";

import { buildAskRequest } from "./api.js";

test("builds the comparison payload expected by FastAPI", () => {
  assert.deepEqual(
    buildAskRequest("compare results", ["paper-a", "paper-b"], "compare"),
    {
      path: "/api/compare",
      body: {
        paper_a: "paper-a",
        index_a: 0,
        paper_b: "paper-b",
        index_b: 0,
      },
    },
  );
});

test("preserves the chat payload for normal questions", () => {
  assert.deepEqual(
    buildAskRequest("what changed?", ["paper-a"], "chat"),
    {
      path: "/api/chat",
      body: {
        question: "what changed?",
        paper_ids: ["paper-a"],
      },
    },
  );
});

test("rejects comparisons with fewer than two papers", () => {
  assert.throws(
    () => buildAskRequest("compare", ["paper-a"], "compare"),
    /Comparison requires two papers\./,
  );
});
