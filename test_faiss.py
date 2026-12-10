
import time
import faiss
import numpy as np

DIMENSIONS = 512
TOTAL_VECTORS = 100000

rng = np.random.default_rng(42)

vectors = rng.random(
    (TOTAL_VECTORS, DIMENSIONS),
    dtype=np.float32
)

faiss.normalize_L2(vectors)

index = faiss.IndexFlatIP(DIMENSIONS)

start = time.perf_counter()
index.add(vectors)
build_time = time.perf_counter() - start

query = vectors[12345:12346].copy()

start = time.perf_counter()
scores, ids = index.search(query, 10)
search_time = time.perf_counter() - start

print("========== FAISS BENCHMARK ==========")
print(f"Indexed vectors: {index.ntotal}")
print(f"Dimensions: {index.d}")
print(f"Index build time: {build_time:.3f}s")
print(f"Search time: {search_time * 1000:.3f}ms")
print(f"Expected vector ID: 12345")
print(f"Retrieved vector ID: {ids[0][0]}")
print(f"Similarity: {scores[0][0]:.6f}")
print(f"Test passed: {ids[0][0] == 12345}")
