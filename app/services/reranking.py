from functools import lru_cache

MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L6-v2"

@lru_cache(maxsize=1)
def get_reranker_model():
    from sentence_transformers import CrossEncoder

    return CrossEncoder(MODEL_NAME)


def rerank(query:str , hits: list[dict] , limit:int , model = None) -> list[dict]:
    if not hits:
        return []
    
    if model is None:
        model = get_reranker_model()
        
    pairs = [(query , hit["content"]) for hit in hits]
    scores = model.predict(pairs)
    
    if len(scores) != len(hits):
        raise ValueError("Reranker returned an unexpected number of scores")
    
    ranked =[ {
        **hit,
         "rrf_score" : hit["score"],
         "score" : float(score),
    }
        for hit , score in zip(hits , scores)
    ]
    
    ranked.sort(key=lambda hit: (-hit["score"], hit["chunk_id"]))

    return ranked[:limit]
    