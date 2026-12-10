from pathlib import Path
import numpy as np
import faiss


class VectorIndex:
    def __init__(self, dimension=512):
        self.dimension = dimension
        self.index = faiss.IndexFlatIP(dimension)

    def add(self, vectors):
        vectors = np.ascontiguousarray(
            vectors, dtype=np.float32
        ).reshape(-1, self.dimension)

        faiss.normalize_L2(vectors)
        self.index.add(vectors)

    def search(self, vector, top_k=10):
        vector = np.ascontiguousarray(
            vector, dtype=np.float32
        ).reshape(1, self.dimension)

        faiss.normalize_L2(vector)

        scores, indices = self.index.search(
            vector, top_k
        )

        return scores[0], indices[0]

    def save(self, path):
        Path(path).parent.mkdir(
            parents=True, exist_ok=True
        )
        faiss.write_index(self.index, str(path))

    def load(self, path):
        self.index = faiss.read_index(str(path))

    def count(self):
        return self.index.ntotal