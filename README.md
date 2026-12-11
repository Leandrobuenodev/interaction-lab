# Interaction Lab

Interaction Lab is a local demonstration of LLM interaction patterns using Telária, a fictional telecom provider. The interface, prompts, and business examples are in Portuguese.

React, TypeScript, Vite, and React Router provide the seven-page UI. The Vite development server proxies `/api` to FastAPI on loopback. The Python backend validates requests and model output with Pydantic, reads fictional data from JSON, and sends requests to local model servers over HTTP. Selected pages use Remotion Player to illustrate steps from the returned execution data.

| Page | What it demonstrates |
| --- | --- |
| Home | Navigation to all six demonstrations |
| Prompt Engineering | Three prompt files including a few-shot version, an optional edit for a single run, and inspection of the effective prompt, input, response, and provider metrics |
| Context Engineering | Context selection and assembly, with sequential broad and selected runs, exact messages and token usage analysis |
| Function & Tool Calling | Function calling through model proposals for two local tools, validated arguments, backend execution, and tool results returned to the model |
| Structured Outputs | Pydantic JSON Schema sent in Ollama's native `format` field, followed by structural and semantic checks |
| Guardrails | Prompt injection mitigation through pattern checks, fixed demo identity, restricted tools, and separate handling for user instructions and untrusted content |
| Deterministic Enforcement | An official amount looked up by invoice ID and a mandatory review rule for amounts strictly above BRL 500 |

## Local inference and requirements

Use Python 3.11+ and Node.js 20+ with npm. Validation used Python 3.14 and Node.js 22. The backend starts on its own and routes still report provider availability when no model server is running.

For inference, run an existing local Ollama instance with `qwen3:4b` already installed. Context Engineering also offers a Bonsai 2 27B selection through a separately started llama.cpp or compatible server exposing `/health`, `/v1/models` with one model ID, and `/v1/chat/completions`. Load the intended model on that server. The application uses the reported model ID and does not identify its weights. See the [llama.cpp server API](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

| Backend variable | Local example or default |
| --- | --- |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` (default) |
| `OLLAMA_MODEL` | `qwen3:4b` (default) |
| `OLLAMA_TIMEOUT_SECONDS` | `120` seconds for inference reads, with shorter connection limits (default) |
| `LLAMA_CPP_BASE_URL` | `http://127.0.0.1:8080` (optional, no `/v1` suffix) |
| `INTERACTION_LAB_MODEL_MANAGER` | Optional path to a trusted, separately installed legacy Windows/WSL manager. Leave unset for standalone use. A configured llama.cpp URL takes precedence. |

Use trusted local server URLs. In standalone mode, the operator starts and stops model servers and manages their resource use. The application serializes provider requests within its process. Model weights, provider binaries and the optional manager are separate installations. The application does not download models.

## Run locally

Run from the project root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
OLLAMA_BASE_URL=http://127.0.0.1:11434 OLLAMA_MODEL=qwen3:4b OLLAMA_TIMEOUT_SECONDS=120 \
  .venv/bin/uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. The API health route is `GET /api/health`. FastAPI serves its API documentation at `http://127.0.0.1:8000/docs` when the backend is running.

## Automated testing and build

```sh
python3 -m unittest discover -s backend/tests -v
python3 -m compileall -q backend/app backend/tests
cd frontend
npm ci
npm run typecheck
npm run build
```

The backend suite uses local fixtures and provider substitutes. A passing suite does not establish model compatibility or inference quality. Python dependencies are version ranges. The frontend has a lockfile.

For the two preset questions, the context selector reduced 18 candidate items to 6 for plan comparison and 5 for billing. These are local assembly counts. Historical development notes reported both shorter and longer end-to-end runs after context selection. Those timings and token counts lack primary run records and were not reverified. A smaller input can still produce a longer answer or take more time. Token counts are reported by each provider and should be compared within the same tokenizer and setup.

A response can satisfy the JSON Schema while using an incorrect plan price or omitting required human review. The app reports structural and semantic validation separately. A known gap is that a refund response can pass semantic validation with a populated monthly plan price when the refund amount and review fields are correct. Structured output examples marked as fixtures are deterministic validator inputs. In the refund demo, the backend requires review for the fictional BRL 750 charge even if the user claims BRL 450. The function never authorizes or executes a real refund.

The input guardrail recognizes a limited set of patterns and can miss or misclassify input. The identity is fixed by the backend for the demo. Keep the API local and use fictional inputs. The app has no production authentication or persistent experiment storage.

Project-owned code and the in-source artwork supplied with this snapshot are covered by the [MIT License](LICENSE). Dependencies and model files have separate terms. See [Third-party notices](THIRD_PARTY_NOTICES.md).
