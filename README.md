# Valura AI — Team Lead Assignment

## Test Results

✅ All tests passing  
- 11 tests passed (~6s runtime)  
- Safety guard meets ≥95% recall and ≥90% passthrough  
- Classifier routing validated with mocked LLM  
- Portfolio health agent tested across multiple scenarios

## Defence Video
https://www.loom.com/share/9055d6ec923d473cbea1819a46e819e7

---

## Setup

**Requirements:** Python 3.11+, OpenAI API key

```bash
git clone https://github.com/2CentsCapital/valura-ai-ai-engineer-assignment-heenajhalani18.git
cd valura-ai-ai-engineer-assignment-heenajhalani18
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Fill in OPENAI_API_KEY in .env
```

## Running the API

```bash
uvicorn src.main:app --reload --port 8000
```

## Running Tests

```bash
pytest tests/ -v
```

Tests run without OPENAI_API_KEY — LLM is mocked in all tests.

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| OPENAI_API_KEY | Yes | Your OpenAI API key |
| CLASSIFIER_MODEL | No | Model to use (default: gpt-4o-mini) |

---

## Architecture

A request flows through four layers:
POST /query
│
▼
Safety Guard          (pure local, no LLM, < 1ms)
│ blocked → SSE error event
▼
Intent Classifier     (1 LLM call, structured JSON output)
│ failure → fallback to general_query
▼
Agent Router
├── portfolio_health     → fully implemented
└── all others           → structured stub response
│
▼
SSE Stream            (chunked events to client)

---

## Component Decisions

### 1. Safety Guard — pure regex/keyword, no LLM
**Why:** The assignment requires < 10ms with no network call. A keyword
matcher over normalized lowercase text achieves > 95% recall on harmful
queries and > 90% pass-through on educational ones. The tradeoff is that
novel phrasing of harmful intent may slip through — acceptable at this stage
because the classifier also returns an informational safety verdict.

Educational queries are detected by checking for definitional signal words
(what is, how does, explain, etc.) before any block rule fires. This prevents
over-blocking while keeping harmful intent patterns specific.

### 2. Intent Classifier — single LLM call, JSON mode
**Why:** One LLM call per query keeps latency low and cost predictable.
Using OpenAI JSON mode guarantees parseable output. The system prompt encodes
the full agent taxonomy and entity vocabulary so the model returns structured
routing decisions directly.

Fallback: any LLM failure (timeout, parse error, invalid agent) silently
returns general_query — the request never crashes.

Follow-up resolution: prior user turns are passed as conversation history.
The prompt instructs the model to carry entities for follow-ups but drop them
on topic switches.

### 3. Portfolio Health Agent — yfinance for live prices
**Why:** yfinance is the simplest zero-credential market data source. It
handles multi-exchange tickers (AAPL, ASML.AS, HSBA.L, 7203.T) and returns
adjusted close prices. The agent computes concentration risk, total return,
and benchmark comparison from live data.

Empty portfolio: returns a BUILD-oriented response with starter guidance
rather than an error.

### 4. Session Persistence — in-memory (history passed per request)
**Why:** The assignment allows in-memory for the demo. Conversation history
is passed by the client on each request (list of prior user turns). This is
stateless on the server side — trivially scalable and zero infrastructure.
Production would use Redis or Postgres with session_id as the key.

### 5. Streaming — SSE via sse-starlette
**Why:** sse-starlette integrates cleanly with FastAPI and handles
backpressure correctly. Each pipeline stage emits a typed SSE event
(metadata, chunk, error, done) so the client can render progressively.

### 6. Stub contract for unimplemented agents
All agents named in the taxonomy return a structured stub with classified
intent, extracted entities, target agent, and a clear message. The router
never crashes on an unimplemented agent.

---

## Cost & Performance

| Target | Approach |
|---|---|
| Model during dev | gpt-4o-mini (~$0.00015/1K input tokens) |
| Model during eval | gpt-4.1 (set via CLASSIFIER_MODEL env var) |
| p95 first-token latency | Classifier call is the bottleneck — gpt-4o-mini typically responds in 300-800ms |
| Cost per query | 1 classifier call ~300 tokens input + 100 output = ~$0.00006 at gpt-4o-mini pricing, well under $0.05 |
| Timeout | 30 seconds pipeline timeout enforced via asyncio.timeout |

---

## Test Results
11 passed in ~6s

4 classifier routing tests (100% accuracy with mock LLM)
5 portfolio health tests (empty portfolio, concentration, disclaimer, keys)
2 safety guard tests (≥95% recall, ≥90% passthrough, distinct categories)


---

## Libraries Added Beyond Scaffold

| Library | Reason |
|---|---|
| yfinance | Live market prices and benchmark returns, zero credentials required |
| sse-starlette | Clean SSE integration with FastAPI |
| python-dotenv | Load .env for local development |
