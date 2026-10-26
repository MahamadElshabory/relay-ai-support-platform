from fastapi import FastAPI
from app.api.routes import auth, tickets, documents

app = FastAPI(title='Relay', description='Sprints 0-2: tenant-safe API + dense retrieval', version='0.1.0')
app.include_router(auth.router)
app.include_router(tickets.router)
app.include_router(documents.router)


@app.get('/health')
def health():
    return {'status': 'ok'}
