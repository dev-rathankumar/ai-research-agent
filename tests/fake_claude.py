"""A stand-in for the Claude API, so tests and design work cost nothing.

It uses the real Anthropic library and only fakes the replies from the server.
"""

import asyncio
import json

import httpx2
from anthropic import AsyncAnthropic

PLAN = {"steps": ["Skills in AI job posts", "How RAG and agents are used", "What to learn first"]}
PAGES = {
    "AI engineer skills 2027": ["https://www.example.com/jobs", "https://example.org/guide"],
    "RAG and agents in production": ["https://example.net/rag", "https://www.example.com/jobs"],
}
# (text, the page it cites)
REPORT = [
    ("Companies want developers who can **build and ship AI features**, not only call a model.",
     "https://www.example.com/jobs"),
    ("\n\n## What employers ask for\n\n| Skill | Why it matters |\n|---|---|\n"
     "| RAG | Answers from company data |\n| Agents | Work that takes several steps |\n"
     "| Evaluation | Proof that it works |\n\n## Where to start\n\n- Build one agent with a real tool\n- ", None),
    ("Put it online so people can try it", "https://example.org/guide"),
    ("\n\n## What is unclear\n\nJob titles differ a lot, so compare the skills, not the titles.\n", None),
]


def message(content, stop_reason):
    return {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "fake", "content": content,
        "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 10},
    }


class FakeClaude(httpx2.AsyncByteStream):
    """One streamed reply: two searches, then the report."""

    def __init__(self, delay=0.0, stop_reason="end_turn", note=None):
        self.delay, self.stop_reason, self.note = delay, stop_reason, note

    async def __aiter__(self):
        for wait, event in self.events():
            await asyncio.sleep(self.delay * wait)
            yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode()

    def events(self):
        self.index = 0
        yield 0, {"type": "message_start", "message": message([], None)}
        if self.note:
            yield from self.text(self.note, None)
        for number, (query, urls) in enumerate(PAGES.items()):
            tool_id = f"srvtoolu_{number}"
            tool = {"type": "server_tool_use", "id": tool_id, "name": "web_search", "input": {}}
            yield from self.block(tool, 12, [
                {"type": "input_json_delta", "partial_json": json.dumps({"query": query})}])
            found = [{"type": "web_search_result", "url": url, "title": url, "encrypted_content": "x",
                      "page_age": None} for url in urls]
            result = {"type": "web_search_tool_result", "tool_use_id": tool_id, "content": found}
            yield from self.block(result, 15, [])
        for text, cites in REPORT:
            yield from self.text(text, cites)
        yield 0, {"type": "message_delta", "usage": {"output_tokens": 10},
                  "delta": {"stop_reason": self.stop_reason, "stop_sequence": None}}
        yield 0, {"type": "message_stop"}

    def text(self, text, cites):
        deltas = [{"type": "text_delta", "text": text[i:i + 12]} for i in range(0, len(text), 12)]
        if cites:
            deltas.insert(0, {"type": "citations_delta", "citation": {
                "type": "web_search_result_location", "url": cites, "title": f"Title of {cites}",
                "encrypted_index": "x", "cited_text": "..."}})
        yield from self.block({"type": "text", "text": "", "citations": []}, 1, deltas)

    def block(self, start, wait, deltas):
        yield wait, {"type": "content_block_start", "index": self.index, "content_block": start}
        for delta in deltas:
            yield 1, {"type": "content_block_delta", "index": self.index, "delta": delta}
        yield 0, {"type": "content_block_stop", "index": self.index}
        self.index += 1


def fake_client(streams=None, delay=0.0, requests=None):
    """Build a client factory. `streams` are the streamed replies, in order."""
    queue = list(streams or [])

    async def reply(request):
        body = json.loads(request.content)
        if requests is not None:
            requests.append(body)
        if not body.get("stream"):
            await asyncio.sleep(delay * 12)
            text = {"type": "text", "text": json.dumps(PLAN), "citations": None}
            return httpx2.Response(200, json=message([text], "end_turn"))
        stream = queue.pop(0) if queue else FakeClaude(delay)
        return httpx2.Response(200, headers={"content-type": "text/event-stream"}, stream=stream)

    return lambda: AsyncAnthropic(
        api_key="test", max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(reply)))
