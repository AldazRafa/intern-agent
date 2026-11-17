# Matching

Compare these systems on the same synthetic profiles and the same Belgian internship set:

1. BM25 (keyword).
2. Vector retrieval (`nomic-embed-text`, and EmbeddingGemma as a comparison).
3. Hybrid: BM25 + vector, fused with reciprocal rank fusion, then `bge-reranker-v2-m3`.
4. Full ranker: weighted score (0.40 skills, 0.25 semantic, 0.15 interests, 0.10 location, 0.10 experience) plus the LLM explanation.

Report Precision@K, NDCG, and MRR against graded labels (0 / 1 / 2). Two labellers work independently. We report Cohen's kappa before disagreements are resolved. The candidate pool for each profile includes the top of every system, so one ranker is not favoured by how the pool was built.
