from slowapi import Limiter
from slowapi.util import get_remote_address

# In production, this should connect to Redis. 
# For Stage 1 foundation, memory fallback is acceptable but we wire it for Redis.
limiter = Limiter(key_func=get_remote_address)