# AI Research Agent

Ask a question. The agent plans the research, searches the web and writes a report with links.

FastAPI back end, React front end, Claude with web search. One Dockerfile, one deploy.

## Run it on your laptop

You need [uv](https://docs.astral.sh/uv/) and Node.js.

1. Copy `.env.example` to `.env` and add your Claude API key.
2. Start the back end: `uv run uvicorn backend.main:app --reload`
3. In a second terminal: `cd frontend && npm install && npm run dev`
4. Open http://localhost:5173

## Run it with Docker

```bash
docker build -t ai-research-agent .
docker run --env-file .env -p 8000:8000 ai-research-agent
```

Open http://localhost:8000

## Settings

| Name | What it does |
|---|---|
| `ANTHROPIC_API_KEY` | Your Claude API key (required) |
| `CLAUDE_MODEL` | The model to use, for example `claude-opus-5-6` or `claude-sonnet-5-6` |
| `DAILY_LIMIT` | How many reports can run per day, for everyone together |

## Tests

`uv run pytest` uses a fake Claude, so it costs nothing.
