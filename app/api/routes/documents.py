from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import delete
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.api.dependencies import TenantContext, get_tenant_context
from app.db.session import get_db
from app.models import KBDocument, KBChunk
from app.repositories.tenant import TenantRepository
from app.schemas.documents import DocumentUpdate, SearchIn
from app.services.documents import extract_text, chunk_text
from app.services.embeddings import get_embedder
from app.services.vectors import get_vector_store
from app.services.retrieval import DenseRetriever

router = APIRouter(tags=['knowledge-base'])


def present(doc):
    return {'id': doc.id, 'filename': doc.filename, 'title': doc.title, 'status': doc.status, 'error': doc.error}


@router.post('/documents', status_code=201)
def upload_document(
    file: UploadFile = File(...), db: Session = Depends(get_db),
    ctx: TenantContext = Depends(get_tenant_context),
    embedder=Depends(get_embedder), vectors=Depends(get_vector_store),
):
    filename = (file.filename or '').rsplit('/', 1)[-1].rsplit('\\', 1)[-1]
    if not (filename.lower().endswith('.pdf') or filename.lower().endswith('.md')):
        raise HTTPException(422, 'Only PDF and Markdown files allowed')
    content = file.file.read(get_settings().max_upload_bytes + 1)
    if len(content) > get_settings().max_upload_bytes:
        raise HTTPException(413, 'Document too large')
    doc = KBDocument(tenant_id=ctx.tenant_id, filename=filename, title=filename, status='processing')
    db.add(doc)
    db.commit()
    try:
        chunks = chunk_text(extract_text(filename, content))
        embeddings = embedder.embed(chunks)
        if len(embeddings) != len(chunks):
            raise ValueError('Embedding count mismatch')
        rows = [KBChunk(tenant_id=ctx.tenant_id, document_id=doc.id, position=i, content=chunk)
                for i, chunk in enumerate(chunks)]
        for row in rows:
            db.add(row)
        db.flush()
        vectors.upsert([{'id': row.id, 'vector': vector, 'payload': {
            'tenant_id': ctx.tenant_id, 'document_id': doc.id, 'content': row.content,
        }} for row, vector in zip(rows, embeddings)], len(embeddings[0]))
        doc.status = 'ready'
        db.commit()
        return present(doc)
    except Exception as exc:
        db.rollback()
        doc = db.get(KBDocument, doc.id)
        doc.status = 'failed'
        doc.error = 'Invalid document or ingestion dependency failure'
        db.commit()
        # If an upsert partially succeeded, best-effort vector cleanup.
        try:
            vectors.delete_document(ctx.tenant_id, doc.id)
        except Exception:
            pass
        raise HTTPException(422, doc.error) from exc


@router.get('/documents')
def list_documents(db: Session = Depends(get_db), ctx: TenantContext = Depends(get_tenant_context)):
    return [present(x) for x in TenantRepository(db, ctx).list(KBDocument)]


@router.get('/documents/{document_id}')
def get_document(document_id: str, db: Session = Depends(get_db), ctx: TenantContext = Depends(get_tenant_context)):
    doc = TenantRepository(db, ctx).get(KBDocument, document_id)
    if not doc:
        raise HTTPException(404, 'Document not found')
    return present(doc)


@router.patch('/documents/{document_id}')
def update_document(document_id: str, data: DocumentUpdate, db: Session = Depends(get_db), ctx: TenantContext = Depends(get_tenant_context)):
    doc = TenantRepository(db, ctx).get(KBDocument, document_id)
    if not doc:
        raise HTTPException(404, 'Document not found')
    doc.title = data.title
    db.commit()
    return present(doc)


@router.delete('/documents/{document_id}', status_code=204)
def delete_document(document_id: str, db: Session = Depends(get_db), ctx: TenantContext = Depends(get_tenant_context), vectors=Depends(get_vector_store)):
    doc = TenantRepository(db, ctx).get(KBDocument, document_id)
    if not doc:
        raise HTTPException(404, 'Document not found')
    try:
        vectors.delete_document(ctx.tenant_id, doc.id)
    except Exception as exc:
        raise HTTPException(503, 'Vector store unavailable; deletion not completed') from exc
    db.execute(delete(KBChunk).where(KBChunk.document_id == doc.id, KBChunk.tenant_id == ctx.tenant_id))
    db.delete(doc)
    db.commit()


@router.post('/knowledge/search')
def search(data: SearchIn, ctx: TenantContext = Depends(get_tenant_context),
           embedder=Depends(get_embedder), vectors=Depends(get_vector_store)):
    try:
        return {'results': DenseRetriever(embedder, vectors).search(ctx.tenant_id, data.query, data.limit)}
    except Exception as exc:
        raise HTTPException(503, 'Search dependency unavailable') from exc
