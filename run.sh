#!/bin/sh
# ./run.sh  ->  http://localhost:8080
# Optional: export GEMINI_API_KEY=...   (AI explanations; the review works without it)
# Offline demo AI for tests: DRISHTI_MOCK_LLM=1
cd "$(dirname "$0")"
[ -f ui/dist/index.html ] || ui/build.sh
exec python3 -m server.app
