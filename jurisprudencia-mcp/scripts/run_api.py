#!/usr/bin/env python3
"""
Script de lanzamiento del servidor FastAPI de AFIRUIS.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import uvicorn

if __name__ == "__main__":
    print("=" * 80)
    print("[+] INICIANDO AFIRUIS API SERVER (FastAPI + Server-Sent Events SSE)")
    print("=" * 80)
    print("  * Servidor Web & UI:     http://localhost:8000")
    print("  * Documentación Swagger: http://localhost:8000/docs")
    print("  * Documentación ReDoc:   http://localhost:8000/redoc")
    print("  * Endpoint SSE Stream:   POST/GET /api/v1/chat/stream")
    print("=" * 80 + "\n")
    
    uvicorn.run("src.api.app:app", host="0.0.0.0", port=8000, reload=False)
