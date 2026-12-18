
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models.tenant import Tenant
from app.models.document import KBDocument
from app.models.chunk import KBChunk


DOCUMENTS_PER_TENANT = 50
CHUNKS_PER_DOCUMENT = 1000

TENANT_NAMES = [
    "PERF-REL401-A",
    "PERF-REL401-B",
]

TOPICS = [
    "Customers can request refunds within 14 days.",
    "Orders are delivered within five business days.",
    "Subscriptions renew automatically every month.",
    "Customers can reset their passwords by email.",
    "Invoices are available in the billing dashboard.",
    "Electronic products include warranty coverage.",
]


def get_or_create_tenant(db, name):
    tenant = db.execute(
        select(Tenant).where(Tenant.name == name)
    ).scalar_one_or_none()

    if tenant is None:
        tenant = Tenant(name=name)
        db.add(tenant)
        db.commit()
        db.refresh(tenant)

    return tenant


def create_chunk_content(document_number, position):
    topic = TOPICS[
        (document_number + position) % len(TOPICS)
    ]

    content = (
        f"Support case {document_number}-{position}. "
        f"{topic}"
    )

    # Add a less frequent search phrase.
    if position % 137 == 0:
        content += " Special escalation priority review."

    return content


def seed_tenant(db, tenant):
    for document_number in range(DOCUMENTS_PER_TENANT):
        filename = f"perf_{document_number:03d}.md"

        existing = db.execute(
            select(KBDocument).where(
                KBDocument.tenant_id == tenant.id,
                KBDocument.filename == filename,
            )
        ).scalar_one_or_none()

        # Allows reruns without duplicating completed documents.
        if existing is not None:
            count = db.scalar(
                select(func.count())
                .select_from(KBChunk)
                .where(
                    KBChunk.document_id == existing.id,
                    KBChunk.tenant_id == tenant.id,
                )
            )

            if count != CHUNKS_PER_DOCUMENT:
                raise RuntimeError(
                    f"Incomplete document {filename}: "
                    f"{count} chunks"
                )

            print(f"Skipping existing: {filename}")
            continue

        document = KBDocument(
            tenant_id=tenant.id,
            filename=filename,
            title=f"Performance Document {document_number}",
            status="ready",
        )

        db.add(document)

        # Flush creates the document ID without committing.
        db.flush()

        chunks = []

        for position in range(CHUNKS_PER_DOCUMENT):
            chunks.append(
                KBChunk(
                    tenant_id=tenant.id,
                    document_id=document.id,
                    position=position,
                    content=create_chunk_content(
                        document_number,
                        position,
                    ),
                )
            )

        db.add_all(chunks)
        db.commit()

        print(
            f"Seeded {filename}: "
            f"{CHUNKS_PER_DOCUMENT} chunks",
            flush=True,
        )


def main():
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql":
            raise RuntimeError("REL-401 requires PostgreSQL")

        for tenant_name in TENANT_NAMES:
            tenant = get_or_create_tenant(db, tenant_name)

            try:
                print(f"\nSeeding {tenant_name}...")
                seed_tenant(db, tenant)
            except Exception:
                db.rollback()
                raise

            chunk_count = db.scalar(
                select(func.count())
                .select_from(KBChunk)
                .where(KBChunk.tenant_id == tenant.id)
            )

            print(
                f"{tenant_name}: {chunk_count} total chunks"
            )

    print("\nPerformance dataset seeding completed.")


if __name__ == "__main__":
    main()
