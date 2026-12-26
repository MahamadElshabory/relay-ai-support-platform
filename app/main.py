
from fastapi import FastAPI
from app.api.routes import auth, tickets, documents, drafts , approvals

app = FastAPI(
    title="Relay",
    description="Tenant-safe API with AI model gateway",
    version="0.1.0",
)

app.include_router(auth.router)
app.include_router(tickets.router)
app.include_router(documents.router)
app.include_router(drafts.router)
app.include_router(approvals.router)


@app.get("/health")
def health():
    return {"status": "ok"}
