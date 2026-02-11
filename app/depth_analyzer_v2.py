# import cv2
# import numpy as np
# from midas_model import midas_model
# import mediapipe as mp

# mp_face_mesh = mp.solutions.face_mesh

# # Landmarks for cheeks and nose
# NOSE_TIP = 1
# LEFT_CHEEK = 234  # Approx landmark
# RIGHT_CHEEK = 454  # Approx landmark

# def detect_moire_patterns(gray_frame):
#     """
#     Detect moiré patterns using frequency domain analysis.
#     High frequency aliasing often appears when filming a screen.
#     """
#     f = np.fft.fft2(gray_frame)
#     fshift = np.fft.fftshift(f)
#     magnitude_spectrum = 20 * np.log(np.abs(fshift) + 1)
    
#     # Measure high-frequency energy
#     h, w = gray_frame.shape
#     corner_area = magnitude_spectrum[0:h//8, 0:w//8]
#     high_freq_score = np.mean(corner_area)
    
#     return high_freq_score > 15  # Threshold for moiré detection

# def detect_screen_edges(frame):
#     """
#     Detect potential screen edges (rectangular contours).
#     """
#     gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
#     edges = cv2.Canny(gray, 50, 150)
#     contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
#     # Check for large rectangular contours (likely screen)
#     for c in contours:
#         x, y, w, h = cv2.boundingRect(c)
#         area = cv2.contourArea(c)
#         if area > 0.3 * frame.shape[0] * frame.shape[1]:  # Large contour covering screen
#             return True
#     return False

# def relative_depth_between_landmarks(depth_map, landmarks, w, h):
#     """
#     Compute relative depth difference between nose and cheeks.
#     """
#     def to_pixel(idx):
#         lm = landmarks[idx]
#         return int(lm.x * w), int(lm.y * h)

#     nose_px = to_pixel(NOSE_TIP)
#     left_px = to_pixel(LEFT_CHEEK)
#     right_px = to_pixel(RIGHT_CHEEK)

#     nose_depth = depth_map[nose_px[1], nose_px[0]]
#     left_depth = depth_map[left_px[1], left_px[0]]
#     right_depth = depth_map[right_px[1], right_px[0]]

#     # Higher difference => real 3D face
#     return abs(nose_depth - left_depth) + abs(nose_depth - right_depth)

# def detect_depth_flatness_v2(video_path, num_frames=5, depth_threshold=0.3):
#     """
#     Analyze depth maps over multiple frames to detect flatness and screen replays.
#     """
#     cap = cv2.VideoCapture(video_path)
#     total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
#     frame_indices = np.linspace(0, max(total_frames - 1, 0), num_frames).astype(int)

#     depth_variances = []
#     relative_depths = []
#     moire_detected = False
#     edges_detected = False

#     with mp_face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1, refine_landmarks=True) as face_mesh:
#         for idx in frame_indices:
#             cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
#             ret, frame = cap.read()
#             if not ret:
#                 continue

#             frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
#             results = face_mesh.process(frame_rgb)

#             if not results.multi_face_landmarks:
#                 continue

#             landmarks = results.multi_face_landmarks[0].landmark
#             depth_map = midas_model.estimate_depth(frame_rgb)
#             depth_variances.append(np.std(depth_map))

#             # Relative depth between nose and cheeks
#             relative_depth = relative_depth_between_landmarks(depth_map, landmarks, frame.shape[1], frame.shape[0])
#             relative_depths.append(relative_depth)

#             # Screen artifacts
#             gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
#             if detect_moire_patterns(gray):
#                 moire_detected = True
#             if detect_screen_edges(frame):
#                 edges_detected = True

#     cap.release()

#     avg_depth_variance = np.mean(depth_variances) if depth_variances else 0.0
#     avg_relative_depth = np.mean(relative_depths) if relative_depths else 0.0

#     likely_replay = (
#         avg_depth_variance < depth_threshold or
#         avg_relative_depth < 0.05 or
#         moire_detected or
#         edges_detected
#     )

#     return {
#         "avg_depth_variance": round(float(avg_depth_variance), 5),
#         "avg_relative_depth": round(float(avg_relative_depth), 5),
#         "moire_detected": moire_detected,
#         "edges_detected": edges_detected,
#         "likely_replay": likely_replay
#     }

import cv2
import numpy as np
from midas_model import midas_model
import mediapipe as mp

mp_face_mesh = mp.solutions.face_mesh

NOSE_TIP = 1
LEFT_CHEEK = 234
RIGHT_CHEEK = 454


def relative_depth(depth_map, landmarks, w, h):
    """Get relative depth between nose and cheeks."""
    def to_pixel(idx):
        lm = landmarks[idx]
        return int(lm.x * w), int(lm.y * h)

    nose_px = to_pixel(NOSE_TIP)
    left_px = to_pixel(LEFT_CHEEK)
    right_px = to_pixel(RIGHT_CHEEK)

    nose_depth = depth_map[nose_px[1], nose_px[0]]
    left_depth = depth_map[left_px[1], left_px[0]]
    right_depth = depth_map[right_px[1], right_px[0]]

    return abs(nose_depth - left_depth) + abs(nose_depth - right_depth)


def detect_depth_parallax(video_path, num_frames=5, depth_threshold=0.3, temporal_threshold=0.02):
    cap = cv2.VideoCapture(video_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frame_indices = np.linspace(0, max(total_frames - 1, 0), num_frames).astype(int)

    frame_depth_variances = []
    relative_depths = []

    with mp_face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1, refine_landmarks=True) as face_mesh:
        for idx in frame_indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = cap.read()
            if not ret:
                continue

            h, w = frame.shape[:2]
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = face_mesh.process(frame_rgb)
            if not results.multi_face_landmarks:
                continue

            landmarks = results.multi_face_landmarks[0].landmark
            depth_map = midas_model.estimate_depth(frame_rgb)
            frame_depth_variances.append(np.std(depth_map))

            rel_depth = relative_depth(depth_map, landmarks, w, h)
            relative_depths.append(rel_depth)

    cap.release()

    avg_depth_var = np.mean(frame_depth_variances) if frame_depth_variances else 0.0
    avg_rel_depth = np.mean(relative_depths) if relative_depths else 0.0
    temporal_rel_var = np.std(relative_depths) if len(relative_depths) > 1 else 0.0

    likely_flat = (avg_depth_var < depth_threshold or temporal_rel_var < temporal_threshold)

    return {
        "avg_depth_variance": round(float(avg_depth_var), 5),
        "avg_relative_depth": round(float(avg_rel_depth), 5),
        "temporal_relative_variance": round(float(temporal_rel_var), 5),
        "likely_flat": likely_flat
    }
