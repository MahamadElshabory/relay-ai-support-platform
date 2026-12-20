
from sqlalchemy.orm import Session

from app.api.dependencies import TenantContext
from app.services.embeddings import OllamaEmbeddings
from app.services.vectors import QdrantVectors
from app.services.retrieval import (
    DenseRetriever,
    SparseRetriever,
    HybridRetriever,
)
from app.services.agent.runner import AgentTool
from app.services.agent.tools.search_kb import (
    build_search_kb_tool,
)

from app.services.agent.tools.get_ticket_history import (
    build_ticket_history_tool,
)

from app.services.agent.tools.lookup_order import (
    build_lookup_order_tool,
)




def build_agent_tools(
    *,
    ctx: TenantContext,
    db: Session,
    embedder: OllamaEmbeddings,
    vectors: QdrantVectors,
) -> list[AgentTool]:

    dense = DenseRetriever(embedder, vectors)

    sparse = SparseRetriever(db, ctx)

    hybrid = HybridRetriever(dense, sparse)

    search_tool = build_search_kb_tool(
        tenant_id=ctx.tenant_id,
        retriever=hybrid,
    )
    
    history_tool = build_ticket_history_tool(
        ctx=ctx,
        db=db,
    )
    
    order_tool = build_lookup_order_tool(
        ctx=ctx,
        db=db,
    )

    return [search_tool, history_tool, order_tool]
