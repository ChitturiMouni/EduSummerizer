# EduSummerizer OpenAI API Configuration Fix

## Root Cause
`.env` stores `OPENAI_API_KEY = gsk_...` (a **Groq** key), but all backend modules
use the OpenAI SDK pointed at OpenAI.com. Groq keys are rejected by OpenAI → `401 token_invalidated`.

## Plan
- [x] 1. Add `OPENAI_BASE_URL` to `config.py` (defaults to Groq) so the SDK talks to Groq.
- [x] 2. Create `backend/ai_client.py` central module (single ledger for key, model, base_url).
- [x] 3. Update all 7 backend modules to use the central client instead of re-reading env vars.
- [x] 4. Ensure no hardcoded keys remain and no key is exposed in frontend.
- [x] 5. Add `.gitignore` (ignores `.env`) so the key is never committed.
- [x] 6. Add `OPENAI_BASE_URL` to `.env` (without exposing the key value).
- [x] 7. Restart/reload the server so the new configuration is picked up.
