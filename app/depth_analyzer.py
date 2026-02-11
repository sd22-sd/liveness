# depth_analyzer.py
import cv2
import numpy as np
from midas_model import midas_model

def detect_depth_flatness(video_path, num_frames=5, threshold=0.05):
    cap = cv2.VideoCapture(video_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frame_indices = np.linspace(0, max(total_frames-1, 0), num_frames).astype(int)

    depth_variances = []
    for idx in frame_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if not ret:
            continue

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        depth_map = midas_model.estimate_depth(frame_rgb)
        depth_variances.append(np.std(depth_map))

    cap.release()

    avg_depth_var = np.mean(depth_variances) if depth_variances else 0.0
    return {
        "avg_depth_variance": round(float(avg_depth_var), 5),
        "likely_replay": avg_depth_var < threshold
    }
