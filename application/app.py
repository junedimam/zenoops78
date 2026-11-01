from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import os
import socket

app = FastAPI(title="KubeBastion")

@app.get("/", response_class=HTMLResponse)
def status_dashboard():
    version = os.getenv("APP_VERSION", "1.0.0")
    hostname = socket.gethostname()
    return f"""
    <html>
      <head>
        <title>KubeBastion Status</title>
        <style>
          body {{ font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }}
          .card {{ background: #1e293b; padding: 2rem 3rem; border-radius: 12px; border: 1px solid #334155; box-shadow: 0 10px 25px rgba(0,0,0,0.4); }}
          .badge {{ background: #10b981; color: #064e3b; padding: 4px 10px; border-radius: 999px; font-weight: bold; font-size: 0.85rem; }}
          p {{ color: #94a3b8; margin: 0.5rem 0; }}
        </style>
      </head>
      <body>
        <div class="card">
          <h2>KubeBastion Platform <span class="badge">HEALTHY</span></h2>
          <p><strong>Environment / Version:</strong> {version}</p>
          <p><strong>Pod Hostname:</strong> {hostname}</p>
        </div>
      </body>
    </html>
    """

@app.get("/health")
def health():
    return {"status": "ok"}
