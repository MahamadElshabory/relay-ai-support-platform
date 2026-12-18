import hashlib
import json
from functools import lru_cache

from fastapi.encoders import jsonable_encoder
from redis import Redis

from app.core.config import get_settings


class SearchCache :
    
    TTL_SECONDS = 300  # 5 mins
    CONFIG_VERSION = "v1"
    
    def __init__(self, client: Redis):
        self.client = client
        
    def _revision_key(self, tenant_id: str) -> str:
        return f"relay:search:revision:{tenant_id}"
    
    def _cache_key(self, tenant_id: str, mode: str, query: str, limit: int, revision: str ) -> str:
        
        normalized_query = " ".join(query.split())
        
        query_hash = hashlib.sha256(
            normalized_query.encode("utf-8")
        ).hexdigest()
        
        return (
            f"relay:search:{tenant_id}:"
            f"{self.CONFIG_VERSION}:{revision}:"
            f"{mode}:{limit}:{query_hash}"
        )
         
    
    def get(self,tenant_id: str, mode: str, query: str,limit: int,):
        
        revision = (self.client.get(self._revision_key(tenant_id))or "0")
        
        key = self._cache_key(tenant_id, mode, query, limit, revision)
        
        cached = self.client.get(key)
        
        if cached is None:
            return None , revision
        
        return json.loads(cached), revision
    
    
    def set(self, tenant_id: str, mode: str, query: str, limit: int, revision: str, response: dict, ):
        
        current_revision = ( self.client.get(self._revision_key(tenant_id)) or "0" )

        if current_revision != revision:
            return False

        key = self._cache_key(tenant_id, mode, query, limit, revision )
        
        self.client.setex(key, self.TTL_SECONDS, json.dumps(jsonable_encoder(response)),)
        
        return True
    
    def invalidate_tenant(self, tenant_id: str):
        self.client.incr(self._revision_key(tenant_id))
        
        
@lru_cache(maxsize=1)
def get_search_cache():
    client = Redis.from_url(
        get_settings().redis_url,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
        )

    return SearchCache(client)

        