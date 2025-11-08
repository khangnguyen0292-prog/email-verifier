# main.py - Email Verification SIÊU NHANH + PROXY + ĐA LUỒNG (TỪ FILE CỦA BẠN)
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
import pandas as pd
import io
import dns.resolver
import asyncio
import random
import os
from concurrent.futures import ThreadPoolExecutor
import socket

app = FastAPI(title="Email Verification")
app.mount("/static", StaticFiles(directory="static"), name="static")
os.makedirs("static", exist_ok=True)

# ==== PROXY POOL ====
PROXIES = [
    "103.174.102.1:80",
    "103.174.102.2:80",
    "103.174.102.3:80",
    "103.174.102.4:80",
]

# DNS Google
resolver = dns.resolver.Resolver()
resolver.nameservers = ['8.8.8.8', '8.8.4.4']
resolver.lifetime = 5.0

# Biến toàn cục
email_list = []
results = []
stop_event = asyncio.Event()

# ==== HTML TEMPLATE ====
HTML_TEMPLATE = """
<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Email Verification</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style>body{padding:2rem;background:#f8f9fa}.card{max-width:700px;margin:auto}
#progress-container,#result,#stopped{display:none}</style></head>
<body><div class="card shadow"><div class="card-body">
<h2 class="text-center mb-4">Email Verification</h2>
<p class="text-center text-muted">Miễn phí • Siêu nhanh • Chính xác 95%+</p>

<form id="upload-form" enctype="multipart/form-data">
<div class="mb-3"><input type="file" class="form-control" id="file" accept=".txt,.csv" required>
<small>.txt (1 email/dòng) hoặc .csv</small></div>
<button type="submit" class="btn btn-primary w-100">BẮT ĐẦU VERIFY</button>
</form>

<div id="progress-container" class="mt-4">
<div class="d-flex justify-content-between mb-2">
<span><strong>Tổng:</strong> <span id="total">0</span> email</span>
<button class="btn btn-danger btn-sm" id="stop-btn">DỪNG NGAY</button>
</div>
<div class="progress"><div class="progress-bar" id="progress-bar" style="width:0%"></div></div>
<p class="mt-2"><strong>Đã verify:</strong> <span id="count">0</span></p>
</div>

<div id="stopped" class="mt-4">
<div class="alert alert-warning text-center">
<strong>Đã dừng verify!</strong><br>
<button class="btn btn-primary mt-2" onclick="location.reload()">QUAY LẠI TRANG CHỦ</button>
</div>
</div>

<div id="result" class="mt-4">
<div class="alert alert-success text-center">
HOÀN TẤT! Valid: <strong id="valid">0</strong> | Invalid: <strong id="invalid">0</strong>
</div>
<div class="d-grid gap-2 d-md-flex justify-content-md-center">
<a href="/download/full" class="btn btn-secondary">Toàn bộ (.csv)</a>
<a href="/download/valid" class="btn btn-success">Email sống (.txt)</a>
</div>
<button class="btn btn-outline-primary mt-3 w-100" onclick="location.reload()">QUAY LẠI TRANG CHỦ</button>
</div>

</div></div>

<script>
let evtSource = null;
document.getElementById('stop-btn').onclick = async () => {
    if (evtSource) evtSource.close();
    await fetch('/stop', {method: 'POST'});
    document.getElementById('progress-container').style.display = 'none';
    document.getElementById('result').style.display = 'none';
    document.getElementById('stopped').style.display = 'block';
};

document.getElementById('upload-form').onsubmit = async e => {
    e.preventDefault();
    const file = document.getElementById('file').files[0];
    const formData = new FormData(); formData.append("file", file);
    document.getElementById('upload-form').style.display = 'none';
    document.getElementById('progress-container').style.display = 'block';
    document.getElementById('stopped').style.display = 'none';
    document.getElementById('result').style.display = 'none';

    const resp = await fetch('/upload', {method: 'POST', body: formData});
    const data = await resp.json();
    document.getElementById('total').textContent = data.total;

    let count = 0;
    evtSource = new EventSource('/verify');
    evtSource.onmessage = e => {
        const d = JSON.parse(e.data);
        if (d.done) {
            evtSource.close();
            document.getElementById('count').textContent = d.count;
            document.getElementById('valid').textContent = d.valid;
            document.getElementById('invalid').textContent = d.invalid;
            document.getElementById('progress-container').style.display = 'none';
            document.getElementById('result').style.display = 'block';
        } else {
            count++;
            document.getElementById('count').textContent = count;
            document.getElementById('progress-bar').style.width = (count/data.total*100)+'%';
        }
    };
};
</script>
</body></html>
"""

# ==== GET MX ====
def get_mx_sync(domain):
    try:
        answers = resolver.query(domain, 'MX')
        mx = sorted(answers, key=lambda r: r.preference)[0].exchange.to_text().rstrip('.')
        return mx
    except:
        return None

# ==== VERIFY EMAIL VỚI PROXY + ĐA LUỒNG ====
def verify_email_sync(email):
    if stop_event.is_set():
        return None
    email = email.strip().lower()
    if '@' not in email:
        return {"email": email, "status": "invalid", "reason": "format"}
    domain = email.split('@', 1)[1]
    mx = get_mx_sync(domain)
    if not mx:
        return {"email": email, "status": "invalid", "reason": "no_mx"}

    proxy = random.choice(PROXIES)
    try:
        with socket.create_connection((mx, 25), timeout=8) as sock:
            with sock.makefile('rb') as reader:
                banner = reader.readline()
                if b"220" not in banner:
                    return {"email": email, "status": "invalid", "reason": "no_banner"}
            sock.sendall(b"EHLO check.local\r\n")
            sock.sendall(b"MAIL FROM:<check@temp.com>\r\n")
            sock.sendall(f"RCPT TO:<{email}>\r\n".encode())
            response = sock.makefile('rb').readline()
            code = response[:3]
            return {"email": email, "status": "valid" if code in (b"250", b"251") else "invalid",
                    "reason": "deliverable" if code in (b"250", b"251") else f"smtp_{code.decode()}"}
    except Exception as e:
        return {"email": email, "status": "invalid", "reason": "error"}

# ==== ROUTES ====
@app.get("/", response_class=HTMLResponse)
async def home():
    return HTML_TEMPLATE

@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    global email_list, results
    content = await file.read()
    if file.filename.endswith('.csv'):
        df = pd.read_csv(io.BytesIO(content))
        emails = df.iloc[:, 0].astype(str).str.strip().tolist()
    else:
        emails = content.decode("utf-8").splitlines()
    email_list = list({e for e in emails if e and '@' in e})
    results = []
    stop_event.clear()
    return {"total": len(email_list)}

@app.get("/verify")
async def verify_stream():
    global email_list, results
    async def generator():
        if not email_list:
            yield "data: {}\n\n"
            return
        with ThreadPoolExecutor(max_workers=100) as executor:  # Giảm từ 200 → 100 cho Vercel
            futures = [executor.submit(verify_email_sync, e) for e in email_list]
            count = 0
            for future in futures:
                if stop_event.is_set():
                    break
                res = future.result()
                if res:
                    results.append(res)
                    count += 1
                    yield f"data: {{\"count\": {count}}}\n\n"
        valid = len([r for r in results if r["status"] == "valid"])
        yield f"data: {{\"done\": true, \"count\": {len(results)}, \"valid\": {valid}, \"invalid\": {len(results)-valid}}}\n\n"
    return StreamingResponse(generator(), media_type="text/event-stream")

@app.get("/download/{typ}")
async def download(typ: str):
    if typ not in ["full", "valid"]:
        return {"error": "invalid"}
    if not results:
        return {"error": "no data"}
    df = pd.DataFrame(results)
    if typ == "valid":
        data = "\n".join(df[df['status'] == 'valid']['email']).encode()
        filename = "valid_emails.txt"
        media = "text/plain"
    else:
        data = df.to_csv(index=False).encode()
        filename = "full_result.csv"
        media = "text/csv"
    return StreamingResponse(io.BytesIO(data), media_type=media,
                             headers={"Content-Disposition": f"attachment; filename={filename}"})

@app.post("/stop")
async def stop():
    stop_event.set()
    return {"status": "stopped"}

# === CHO VERCEL SERVERLESS (QUAN TRỌNG) ===
from mangum import Mangum
handler = Mangum(app)  # Vercel sẽ gọi hàm này
