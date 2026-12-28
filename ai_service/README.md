# MF Stocks AI Research Service — M1

A separate Python/FastAPI service for the existing Node.js MF Stocks Dashboard.

## M1 scope

- Health endpoint for Render.
- OpenAI Responses API connectivity.
- Grounded research endpoint that requires evidence supplied by the dashboard.
- Optional service-to-service token authentication.
- No new market-data provider and no fabricated financial values.

The current Node.js dashboard already retrieves market data from sources including Yahoo Finance and MFAPI, and contains stock/market analysis logic. M1 deliberately does not duplicate that pipeline. The Node-to-Python evidence adapter is the next integration task after mapping the exact existing stock endpoints and response schemas.

## Local setup

From the repository root:

```bash
cd ai_service
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `OPENAI_API_KEY` in `.env`. Do not commit `.env`.

Run:

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8001
```

Check `http://127.0.0.1:8001/health`.

## Research API

`POST /api/ai/research`

When `AI_SERVICE_TOKEN` is configured, send it in `X-AI-Service-Token`.

Example request:

```json
{
  "symbol": "INFY",
  "exchange": "NSE",
  "question": "Summarise the available fundamentals and risks.",
  "evidence": {
    "source": "Existing dashboard stock-data adapter",
    "as_of": "2026-12-28T10:00:00+05:30",
    "metrics": {
      "latest_close": 1500.0,
      "return_1y_pct": 12.5
    },
    "notes": ["Illustrative payload only; replace with actual dashboard output."]
  }
}
```

The example values are placeholders, not live market data.

The API rejects an empty evidence object. The model is instructed to distinguish evidence from interpretation and to identify missing information.

## Render deployment

Create a separate **Web Service** in Render:

- Root directory: `ai_service`
- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health`

Environment variables:
- `OPENAI_API_KEY`: secret from OpenAI API project.
- `OPENAI_MODEL`: model enabled for your API project (default in code: `gpt-6.3-astra`; override if unavailable).
- `AI_SERVICE_TOKEN`: generate a long random secret and also configure it in the Node.js service.
- `CORS_ORIGINS`: exact production dashboard origin, plus local origin if needed.

Keep the existing Node.js Render service and its production deployment unchanged. Do not point the production frontend at this service until the Node.js adapter is implemented and tested.

## Security

- Never expose the OpenAI key or service token to browser JavaScript.
- Configure `AI_SERVICE_TOKEN` in Render before public deployment.
- Restrict CORS to the dashboard origin.
- Add rate limiting and request logging before enabling public user access.
