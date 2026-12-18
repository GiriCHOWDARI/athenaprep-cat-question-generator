"""Web service for the CAT question generator (Zoho Catalyst AppSail or any host).

  GET  /              small UI: generate questions and see the validation report
  GET  /health        liveness
  GET  /api/options   sections, templates, backends that have credentials configured
  POST /api/generate  {"section","topic","difficulty","n","seed","backend","passage","judge"}
  POST /api/jobs      same body as /api/generate; returns {"job_id"} at once and runs in the background
  GET  /api/jobs/<id> {"status": "running"|"done"|"error", "result": <generate response>, "elapsed_s"}
  POST /api/validate  {"questions": [<Question dict>, ...], "judge": optional}

Catalyst's AppSail gateway ends a request that runs longer than about 40-60 s with a 408, and a
batch of 5 LLM questions with the blind-solve judge can take longer, so the UI uses /api/jobs.

Credentials come only from environment variables (GROQ_API_KEY, ANTHROPIC_API_KEY,
OPENAI_API_KEY); with none set, the deterministic template backend still works.
Catalyst passes the port in X_ZOHO_CATALYST_LISTEN_PORT.
"""
from __future__ import annotations

import json
import os
import tempfile
import warnings

warnings.filterwarnings("ignore")
# The deployed code directory may be read-only: keep the LLM response cache in /tmp.
os.environ.setdefault("CATQGEN_LLM_CACHE", os.path.join(tempfile.gettempdir(), "catqgen_llm_cache.jsonl"))

from flask import Flask, Response, request  # noqa: E402

from catqgen import service  # noqa: E402

app = Flask(__name__)


def _json(obj, status: int = 200) -> Response:
    def default(o):
        if hasattr(o, "item"):  # numpy scalars
            return o.item()
        if hasattr(o, "tolist"):
            return o.tolist()
        return str(o)
    return Response(json.dumps(obj, default=default, ensure_ascii=False), status=status, mimetype="application/json")


@app.get("/health")
def health():
    return _json({"status": "ok", "backends": service.live_backends()})


@app.get("/api/options")
def options():
    return _json(service.options())


@app.post("/api/generate")
def generate():
    try:
        return _json(service.generate(request.get_json(force=True, silent=True) or {}))
    except ValueError as e:
        return _json({"error": str(e)}, 400)
    except Exception as e:  # surface upstream LLM errors without a stack trace
        return _json({"error": f"{type(e).__name__}: {e}"}, 502)


@app.post("/api/jobs")
def create_job():
    try:
        return _json({"job_id": service.start_job(request.get_json(force=True, silent=True) or {})}, 202)
    except ValueError as e:
        return _json({"error": str(e)}, 400)


@app.get("/api/jobs/<jid>")
def get_job(jid: str):
    j = service.job(jid)
    return _json(j, 200) if j else _json({"error": "unknown or expired job"}, 404)


@app.post("/api/validate")
def validate():
    try:
        return _json(service.validate(request.get_json(force=True, silent=True) or {}))
    except (ValueError, KeyError, TypeError) as e:
        return _json({"error": f"bad question payload: {e}"}, 400)


@app.get("/")
def index():
    return Response(PAGE, mimetype="text/html")


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CAT Question Generator</title>
<style>
:root{--ink:#1d2330;--muted:#5d6675;--line:#dfe3ea;--bg:#f6f7f9;--ok:#1f7a4d;--warn:#a86500;--bad:#b3261e;--accent:#2f5bd3}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;color:var(--ink);background:var(--bg)}
header{padding:20px 28px;border-bottom:1px solid var(--line);background:#fff}h1{margin:0;font-size:20px}
header p{margin:4px 0 0;color:var(--muted)}main{display:grid;grid-template-columns:300px 1fr;gap:24px;padding:24px 28px;max-width:1200px}
@media(max-width:800px){main{grid-template-columns:1fr}}
form{background:#fff;border:1px solid var(--line);border-radius:10px;padding:16px;align-self:start;position:sticky;top:16px}
label{display:block;font-size:13px;color:var(--muted);margin:10px 0 4px}select,input,textarea{width:100%;padding:7px 9px;border:1px solid var(--line);border-radius:6px;font:inherit}
textarea{min-height:90px}button{margin-top:14px;width:100%;padding:9px;border:0;border-radius:6px;background:var(--accent);color:#fff;font-weight:600;cursor:pointer}
button:disabled{opacity:.6}.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:18px;margin-bottom:16px}
.meta{font-size:13px;color:var(--muted)}.pill{display:inline-block;padding:1px 9px;border-radius:99px;font-size:12px;font-weight:600;color:#fff}
.accept{background:var(--ok)}.review{background:var(--warn)}.reject{background:var(--bad)}
pre{white-space:pre-wrap;font:inherit;margin:0}.ctx{background:var(--bg);border-radius:6px;padding:10px;margin:10px 0}
ol.opts{padding-left:0;list-style:none}ol.opts li{padding:3px 0}ol.opts li.key{font-weight:600;color:var(--ok)}
details{margin-top:10px}summary{cursor:pointer;color:var(--accent)}table{border-collapse:collapse;width:100%;font-size:13px;margin-top:8px}
td{border-top:1px solid var(--line);padding:4px 6px;vertical-align:top}.f-error{color:var(--bad)}.f-warning{color:var(--warn)}.err{color:var(--bad)}
</style></head><body>
<header><h1>CAT Question Generator</h1><p>Generate CAT-style questions, then verify the key, options, explanation, duplicates and difficulty independently.</p></header>
<main>
<form id="f">
 <label>Backend</label><select name="backend" id="backend"></select>
 <label>Section</label><select name="section" id="section"><option>QA</option><option>DILR</option><option>VARC</option></select>
 <label>Topic</label><select name="topic" id="topic"></select>
 <input id="freetopic" placeholder="free-text topic (LLM backends)" style="display:none;margin-top:6px">
 <label>Difficulty</label><select name="difficulty"><option>easy</option><option selected>medium</option><option>hard</option></select>
 <label>How many</label><input name="n" type="number" min="1" max="5" value="2">
 <label>Seed</label><input name="seed" type="number" value="7">
 <div id="pwrap" style="display:none"><label>Passage (reading comprehension)</label><textarea name="passage"></textarea></div>
 <label><input type="checkbox" id="judge" style="width:auto"> also run LLM blind-solve judge</label>
 <button id="go">Generate and validate</button>
 <p class="meta" id="status"></p>
</form>
<section id="out"><div class="card meta">Pick options and press Generate. Template questions are deterministic and need no API key.</div></section>
</main>
<script>
let OPT=null;const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
async function init(){OPT=await (await fetch('api/options')).json();
 $('#backend').innerHTML=OPT.backends.map(b=>`<option ${b==OPT.default_backend?'selected':''}>${b}</option>`).join('');
 $('#judge').disabled=OPT.backends.length<2;fill();}
function fill(){const s=$('#section').value,llm=$('#backend').value!=='template';let t=[];
 if(s==='QA')t=Object.entries(OPT.qa_templates).map(([k,v])=>[k,v]);
 if(s==='DILR')t=[['arrangement','Seating arrangement'],['di','Data interpretation']];
 if(s==='VARC')t=llm?[['Reading comprehension','Reading comprehension']]:[['jumble','Para-jumble'],['odd','Odd sentence out']];
 if(llm&&s==='QA')t=[...new Set(Object.values(OPT.qa_templates))].map(v=>[v,v]);
 $('#topic').innerHTML=t.map(([k,v])=>`<option value="${esc(k)}">${esc(v)}</option>`).join('');
 $('#freetopic').style.display=llm?'block':'none';$('#pwrap').style.display=(llm&&s==='VARC')?'block':'none';}
$('#section').onchange=fill;$('#backend').onchange=fill;
function card(it){const q=it.question,r=it.report,fails=r.checks.filter(c=>!c.passed);
 const opts=q.options&&Object.keys(q.options).length?`<ol class="opts">${Object.entries(q.options).map(([k,v])=>`<li class="${k==q.answer?'key':''}">${esc(k)}. ${esc(v)}</li>`).join('')}</ol>`:`<p><b>Answer (TITA):</b> ${esc(q.answer)}</p>`;
 return `<div class="card"><div class="meta"><span class="pill ${r.verdict}">${r.verdict}</span> ${esc(q.id)} · ${esc(q.section)} / ${esc(q.topic)} · target ${esc(q.difficulty)}, predicted ${esc(r.predicted_difficulty)} · ${esc(q.generator)}</div>
 ${q.context?`<div class="ctx"><pre>${esc(q.context)}</pre></div>`:''}<p><pre>${esc(q.stem)}</pre></p>${opts}
 <details><summary>Explanation</summary><pre>${esc(q.explanation)}</pre></details>
 <details ${fails.length?'open':''}><summary>Validation: ${r.checks.length-fails.length}/${r.checks.length} checks passed</summary><table>
 ${r.checks.map(c=>`<tr><td>${c.passed?'pass':`<span class="f-${c.severity}">${c.severity}</span>`}</td><td>${esc(c.name)}</td><td>${esc(c.detail)}</td></tr>`).join('')}</table>
 <p class="meta">Explanation rubric: ${Object.entries(r.scores||{}).map(([k,v])=>`${esc(k)} ${typeof v==='number'?v.toFixed(2):esc(v)}`).join(' · ')}</p></details></div>`;}
$('#f').onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target),body=Object.fromEntries(fd.entries());
 if($('#freetopic').value.trim())body.topic=$('#freetopic').value.trim();
 if($('#judge').checked)body.judge=OPT.backends.find(b=>b!=='template');
 $('#go').disabled=true;$('#status').textContent='Working… (a batch with the judge can take a few minutes on a free Groq key)';
 try{const res=await fetch('api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const j=await res.json();
  if(!res.ok)throw new Error(j.error||res.status);
  let d;for(;;){await new Promise(r=>setTimeout(r,2000));
   const pr=await fetch('api/jobs/'+j.job_id);const s=await pr.json();
   if(!pr.ok)throw new Error(s.error||pr.status);
   if(s.status==='done'){d=s.result;break;}
   if(s.status==='error')throw new Error(s.error);
   $('#status').textContent=`Working… ${s.elapsed_s} s`;}
  $('#out').innerHTML=(d.errors||[]).map(x=>`<div class="card err">${esc(x)}</div>`).join('')+(d.items.map(card).join('')||'<div class="card">No questions produced.</div>');
  $('#status').textContent=`${d.items.length} item(s) from ${d.model||'templates'}`;}
 catch(err){$('#out').innerHTML=`<div class="card err">${esc(err.message)}</div>`;$('#status').textContent='';}
 finally{$('#go').disabled=false;}};
init();
</script></body></html>"""


if __name__ == "__main__":
    port = int(os.environ.get("X_ZOHO_CATALYST_LISTEN_PORT", os.environ.get("PORT", "9000")))
    service.validator()  # warm up before accepting traffic
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
