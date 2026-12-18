# Deploying on Zoho Catalyst AppSail

The web service (`app.py`: browser UI plus `/api/generate` and `/api/validate`) runs as a Catalyst AppSail service on the Python 3.12 managed runtime.

## What you need

- A Catalyst project. Create a new one, for example `catqgen`, in the console. Keeping it separate from your other projects is simplest.
- The Catalyst CLI (Node.js 18 or later): `npm install -g zcatalyst-cli`, then `catalyst login`.
- Optional: a Groq API key from https://console.groq.com/keys. Without it, the service still runs with the deterministic template backend.

## Steps

```bash
# 1. Build the deployable folder: code, data, and Linux wheels for Python 3.12 (about 245 MB)
bash scripts/build_appsail.sh                  # creates build/appsail/

# 2. Link a Catalyst project. Run these in an empty folder outside the repo, e.g. ~/catqgen-catalyst
catalyst init                                  # pick your project; choose AppSail when asked
#   or, in an existing Catalyst project folder:  catalyst appsail:add
#   Answers:
#     runtime ............ Catalyst-Managed Runtime
#     sample app ......... N
#     build path ......... <absolute path to>/athenaprep-cat-question-generator/build/appsail
#     stack .............. Python 3.12
#     startup command .... python3 -u app.py

# 3. Check that app-config.json matches deploy/catalyst/app-config.json
#    (command "python3 -u app.py", memory 512, stack python_3_12), then deploy
catalyst deploy appsail
```

The CLI prints the service URL, which looks like `https://<app>-<id>.development.catalystappsail.in`. Open it to get the UI. `GET /health` should return `{"status": "ok", ...}`.

## Groq key

In the Catalyst console, go to **AppSail → your app → Configuration → Environment Variables** and add these:

| Key | Value |
|---|---|
| `GROQ_API_KEY` | your key |
| `CATQGEN_GROQ_MODEL` | `openai/gpt-oss-120b` (Groq retired `llama-3.3-70b-versatile` in Aug 2026) |

Then restart or redeploy the service. Don't put the key in `app-config.json`, because that file lives next to the code and is easy to commit by mistake. Once the key is set, `GET /health` lists `groq` under `backends`, and the UI offers it.

## Notes

- **Port:** `app.py` listens on `X_ZOHO_CATALYST_LISTEN_PORT`, which Catalyst sets, and falls back to 9000 locally.
- **Writable paths:** the LLM response cache is written to `/tmp`, because the code directory may be read-only.
- **Resources:** the service uses about 190 MB of RAM after warm-up, so 512 MB is enough. Startup takes about 3 seconds, because the knowledge-base index and the difficulty classifier are built in memory.
- **Bundle size:** the bundle is about 245 MB unpacked. That is mostly scipy and numpy, which scikit-learn needs. If Catalyst rejects it for size, raise the app's disk and memory in the console, or remove `sympy` from `requirements-appsail.txt`. Removing `sympy` turns off two QA verifiers, and those items then go to review.
- **Groq rate limits:** a free Groq key allows 8,000 tokens per minute on `openai/gpt-oss-120b`. The app paces its calls to stay under that (`CATQGEN_GROQ_TPM`, default `8000`) and waits and retries when Groq returns 429. One question uses about 2-3k tokens, and the blind-solve judge adds 3 short low-effort solves, so 5 questions with the judge take about 3-5 minutes on a free key. The UI runs the batch as a background job, so that's fine. With a paid Dev-tier key, set `CATQGEN_GROQ_TPM` to your limit (for example `250000`) and batches finish in under a minute. Other knobs: `CATQGEN_LLM_CONCURRENCY` (default 2) and `CATQGEN_GROQ_JUDGE_EFFORT` (default `low`).
- **Groq models:** Groq retires models from time to time. If generation fails with a model-not-found error, set `CATQGEN_GROQ_MODEL` to a current model listed at https://console.groq.com/docs/models.
