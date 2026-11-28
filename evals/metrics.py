


def recall_at_k( ranked_sources : list[str] , expected_source : str , k : int ) -> float :
    
    if k < 1 :
        raise ValueError("k must be greater than or equal to 1")
    
    unique_sources= list(dict.fromkeys(ranked_sources))
    top_k = unique_sources[:k]
    
    return float(expected_source in top_k)


def reciprocal_rank(ranked_sources : list[str] , expected_source : str , k : int ) -> float :
    
    if k < 1 :
            raise ValueError("k must be greater than or equal to 1")
        
    unique_sources= list(dict.fromkeys(ranked_sources))
        
    for rank , source in enumerate(unique_sources[:k] , start=1):
        if source == expected_source:
            return 1.0 / rank
        
    return 0.0
        