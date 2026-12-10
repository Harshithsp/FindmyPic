
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort


ROOT = Path(__file__).resolve().parents[1]


class FaceDetector:

    def __init__(self, input_size=640, threshold=0.5):

        model_path = ROOT / "models/buffalo_l/det_10g.onnx"

        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        options.graph_optimization_level = (
            ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        )

        self.session = ort.InferenceSession(
            str(model_path),
            sess_options=options,
            providers=["CPUExecutionProvider"]
        )

        self.input_name = self.session.get_inputs()[0].name
        self.input_size = input_size
        self.threshold = threshold
        self.strides = [8, 16, 32]
        self.anchor_cache = {}

        print("SCRFD-10GF initialized successfully")

    def get_anchors(self, stride):

        key = (self.input_size, stride)

        if key in self.anchor_cache:
            return self.anchor_cache[key]

        height = self.input_size // stride
        width = self.input_size // stride

        anchors = np.stack(
            np.mgrid[:height, :width][::-1],
            axis=-1
        ).astype(np.float32)

        anchors = anchors.reshape(-1, 2) * stride
        anchors = np.repeat(anchors, 2, axis=0)

        self.anchor_cache[key] = anchors

        return anchors

    def detect(self, image):

        if image is None or image.size == 0:
            raise ValueError("Invalid input image")

        original_h, original_w = image.shape[:2]

        scale = min(
            self.input_size / original_w,
            self.input_size / original_h
        )

        new_w = max(1, int(original_w * scale))
        new_h = max(1, int(original_h * scale))

        resized = cv2.resize(image, (new_w, new_h))

        canvas = np.zeros(
            (self.input_size, self.input_size, 3),
            dtype=np.uint8
        )

        canvas[:new_h, :new_w] = resized

        blob = cv2.dnn.blobFromImage(
            canvas,
            scalefactor=1.0 / 128.0,
            size=(self.input_size, self.input_size),
            mean=(127.5, 127.5, 127.5),
            swapRB=True
        )

        outputs = self.session.run(
            None,
            {self.input_name: blob}
        )

        all_boxes = []
        all_scores = []
        all_landmarks = []

        for i, stride in enumerate(self.strides):

            scores = outputs[i].reshape(-1)
            distances = outputs[i + 3].reshape(-1, 4) * stride
            landmarks = outputs[i + 6].reshape(-1, 5, 2) * stride

            anchors = self.get_anchors(stride)

            valid = scores >= self.threshold

            if not np.any(valid):
                continue

            anchors = anchors[valid]
            distances = distances[valid]
            landmarks = landmarks[valid]
            scores = scores[valid]

            boxes = np.column_stack([
                anchors[:, 0] - distances[:, 0],
                anchors[:, 1] - distances[:, 1],
                anchors[:, 0] + distances[:, 2],
                anchors[:, 1] + distances[:, 3]
            ])

            landmarks += anchors[:, None, :]

            boxes /= scale
            landmarks /= scale

            all_boxes.append(boxes)
            all_scores.append(scores)
            all_landmarks.append(landmarks)

        if not all_boxes:
            return []

        boxes = np.concatenate(all_boxes)
        scores = np.concatenate(all_scores)
        landmarks = np.concatenate(all_landmarks)

        boxes[:, [0, 2]] = np.clip(
            boxes[:, [0, 2]], 0, original_w - 1
        )

        boxes[:, [1, 3]] = np.clip(
            boxes[:, [1, 3]], 0, original_h - 1
        )

        valid = (
            (boxes[:, 2] > boxes[:, 0]) &
            (boxes[:, 3] > boxes[:, 1])
        )

        boxes = boxes[valid]
        scores = scores[valid]
        landmarks = landmarks[valid]

        if len(boxes) == 0:
            return []

        xywh = boxes.copy()
        xywh[:, 2] -= xywh[:, 0]
        xywh[:, 3] -= xywh[:, 1]

        indices = cv2.dnn.NMSBoxes(
            xywh.tolist(),
            scores.tolist(),
            self.threshold,
            0.4
        )

        results = []

        for idx in np.asarray(indices).reshape(-1):

            results.append({
                "bbox": boxes[idx].astype(int).tolist(),
                "confidence": float(scores[idx]),
                "landmarks": landmarks[idx].tolist()
            })

        return sorted(
            results,
            key=lambda face: face["confidence"],
            reverse=True
        )
