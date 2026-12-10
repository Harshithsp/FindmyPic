
import time
import numpy as np
import onnxruntime as ort

options = ort.SessionOptions()
options.intra_op_num_threads = 4
options.inter_op_num_threads = 1
options.graph_optimization_level = (
    ort.GraphOptimizationLevel.ORT_ENABLE_ALL
)

session = ort.InferenceSession(
    "models/buffalo_l/w600k_r50.onnx",
    sess_options=options,
    providers=["CPUExecutionProvider"]
)

input_name = session.get_inputs()[0].name

print("Recognition model initialized")

# Synthetic input for model health testing
blob = np.zeros(
    (1, 3, 112, 112),
    dtype=np.float32
)

start = time.perf_counter()

embedding = session.run(
    None, {input_name: blob}
)[0].flatten()

elapsed = time.perf_counter() - start

print("Embedding dimensions:", embedding.size)
print("Valid output:", np.isfinite(embedding).all())
print("Inference time:", round(elapsed, 3), "seconds")
print("Model health test completed")
