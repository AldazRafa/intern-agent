# Matching

Compare three systems on the same synthetic profiles and the same Belgian internship set:

1. Keyword overlap only.
2. Embedding retrieval only.
3. Full InternAgent ranker: weighted score (0.40 skills, 0.25 semantic, 0.15 interests, 0.10 location, 0.10 experience) plus the LLM rerank.

Report Precision@K and NDCG against human labels. Labels mark which postings a profile should see, not which ones a model invented.
