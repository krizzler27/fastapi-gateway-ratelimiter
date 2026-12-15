TOKEN_BUCKET_LUA = """
-- Inputs sent from python (Everything as text)
-- KEYS[1] = bucket key, eg: rl:token:user1
-- ARGV[1] = capacity (total tokens)
-- ARGV[2] = refill rate (TPS)
-- ARGV[3] = ttl (Clean up for idle user)

-- Convert text to number
local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local ttl = tonumber(ARGV[3])

-- Using redis own clock, to avoid conflict between app servers.
local t = redis.call('TIME') -- {s, ms}
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000

-- Read the saved data of both fields in one command
local data = redis.call('HMGET', KEYS[1], 'tokens', 'last')
local tokens = tonumber(data[1]) or capacity
local last = tonumber(data[2]) or now

-- Refill: add (seconds passed x rate), but never out of capacity
local elapsed = math.max(0, now - last)
tokens = math.min(capacity, tokens + elapsed * refill_rate)

-- Spend one token if exists
local allowed = 0
local retry_ms = 0

if tokens >= 1 then
    tokens = tokens - 1
    allowed = 1
else
    local retry_ms = math.ceil((1 - tokens) / refill_rate * 1000)
end

-- Save the new state. `last = now` is safe even on rejection, because
-- `tokens` already includes the refill up to `now`.

redis.call('HSET', KEYS[1], 'tokens', tokens, 'last', now)

-- An idle bucket would be full after `ttl` seconds anyway, so let Redis delete it
redis.call('EXPIRE', KEYS[1], ttl)

return {allowed, math.floor(tokens), retry_ms}
"""

RL_VIOLATION_LUA = """

local ttl = tonumber(ARGV[1])
local count = redis.call('INCR', KEYS[1])
redis.call('EXPIRE', KEYS[1], ttl)

if count >= 10 then
    redis.call('DEL', KEYS[1])
    return 1
end

return 0
"""
