from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import p1, p2, p3, p4, p5, p6, data, websocket

app = FastAPI(title="VIGIFEU DZ API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {"status": "ok", "service": "vigifeu-dz-api"}

app.include_router(data.router, prefix="/api")
app.include_router(p1.router, prefix="/api/p1", tags=["p1"])
app.include_router(p2.router, prefix="/api/p2", tags=["p2"])
app.include_router(p3.router, prefix="/api/p3", tags=["p3"])
app.include_router(p4.router, prefix="/api/p4", tags=["p4"])
app.include_router(p5.router, prefix="/api/p5", tags=["p5"])
app.include_router(p6.router, prefix="/api/p6", tags=["p6"])
app.include_router(websocket.router, prefix="/api")
