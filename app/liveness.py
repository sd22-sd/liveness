# # import cv2
# # import numpy as np
# # import mediapipe as mp


# import sys, os
# sys.path.append(os.path.dirname(__file__))

# # from depth_analyzer_v2 import detect_depth_flatness_v2  # New depth analysis module

# # # Landmarks for eyes and mouth
# # LEFT_EYE_LANDMARKS = [362, 385, 387, 263, 373, 380]
# # RIGHT_EYE_LANDMARKS = [33, 160, 158, 133, 153, 144]
# # MOUTH_LANDMARKS = [78, 308, 13, 14, 17, 0]
# # NOSE_TIP = 1

# # # Thresholds
# # CLOSED_EAR_THRESHOLD = 0.28
# # BLINK_CONSEC_FRAMES = 2

# # mp_face_mesh = mp.solutions.face_mesh


# # def calculate_ear(eye_landmarks, landmarks, width, height):
# #     def to_pixel(p): return np.array([p.x * width, p.y * height])
# #     points = [to_pixel(landmarks[i]) for i in eye_landmarks]
# #     A = np.linalg.norm(points[1] - points[5])
# #     B = np.linalg.norm(points[2] - points[4])
# #     C = np.linalg.norm(points[0] - points[3])
# #     return (A + B) / (2.0 * C)


# # def calculate_mouth_movement(mouth_coords):
# #     deltas = [np.linalg.norm(np.array(curr) - np.array(prev))
# #               for prev, curr in zip(mouth_coords[:-1], mouth_coords[1:])]
# #     return np.sum(deltas) / len(deltas) if deltas else 0.0


# # def estimate_head_movement(landmark_seq):
# #     if len(landmark_seq) < 2:
# #         return 0.0
# #     deltas = []
# #     for i in range(1, len(landmark_seq)):
# #         prev = landmark_seq[i - 1][NOSE_TIP]
# #         curr = landmark_seq[i][NOSE_TIP]
# #         deltas.append(np.linalg.norm(np.array(curr) - np.array(prev)))
# #     return np.mean(deltas)


# # def detect_texture_artifacts_and_glare(video_path):
# #     cap = cv2.VideoCapture(video_path)
# #     glare_scores = []
# #     texture_scores = []

# #     while cap.isOpened():
# #         ret, frame = cap.read()
# #         if not ret:
# #             break

# #         gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

# #         # Glare detection: bright pixel ratio
# #         glare_score = np.sum(gray > 240) / gray.size
# #         glare_scores.append(glare_score)

# #         # Texture detection using FFT (center spectrum)
# #         f = np.fft.fft2(gray)
# #         fshift = np.fft.fftshift(f)
# #         magnitude_spectrum = 20 * np.log(np.abs(fshift) + 1)
# #         center_area = magnitude_spectrum[
# #             gray.shape[0]//4:3*gray.shape[0]//4,
# #             gray.shape[1]//4:3*gray.shape[1]//4
# #         ]
# #         texture_score = np.mean(center_area)
# #         texture_scores.append(texture_score)

# #     cap.release()

# #     avg_glare = np.mean(glare_scores)
# #     avg_texture = np.mean(texture_scores)

# #     glare_fake = avg_glare > 0.01
# #     texture_fake = avg_texture < 20

# #     return {
# #         "avg_glare": round(avg_glare, 5),
# #         "avg_texture_score": round(avg_texture, 5),
# #         "fake_detected": glare_fake or texture_fake,
# #         "reason": "Spoof indicators: High glare or low texture" if (glare_fake or texture_fake) else "No spoofing detected"
# #     }


# # def detect_liveness(video_path):
# #     cap = cv2.VideoCapture(video_path)
# #     frame_count, blink_count, closed_eyes_frames = 0, 0, 0
# #     mouth_seq, landmark_seq = [], []

# #     with mp_face_mesh.FaceMesh(static_image_mode=False, max_num_faces=1, refine_landmarks=True) as face_mesh:
# #         while cap.isOpened():
# #             success, frame = cap.read()
# #             if not success:
# #                 break
# #             h, w = frame.shape[:2]
# #             rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
# #             results = face_mesh.process(rgb)

# #             if results.multi_face_landmarks:
# #                 landmarks = results.multi_face_landmarks[0].landmark
# #                 left_ear = calculate_ear(LEFT_EYE_LANDMARKS, landmarks, w, h)
# #                 right_ear = calculate_ear(RIGHT_EYE_LANDMARKS, landmarks, w, h)
# #                 ear_avg = (left_ear + right_ear) / 2.0

# #                 if ear_avg < CLOSED_EAR_THRESHOLD:
# #                     closed_eyes_frames += 1
# #                 else:
# #                     if closed_eyes_frames >= BLINK_CONSEC_FRAMES:
# #                         blink_count += 1
# #                     closed_eyes_frames = 0

# #                 mouth_center = np.mean([[landmarks[i].x, landmarks[i].y] for i in MOUTH_LANDMARKS], axis=0)
# #                 mouth_seq.append(mouth_center)

# #                 landmark_seq.append([(lm.x, lm.y, lm.z) for lm in landmarks])

# #             frame_count += 1

# #     cap.release()

# #     head_score = estimate_head_movement(landmark_seq)
# #     mouth_score = calculate_mouth_movement(mouth_seq)
# #     spoof = detect_texture_artifacts_and_glare(video_path)
# #     depth_result = detect_depth_flatness_v2(video_path)  # Improved depth + screen check

# #     # Check for replay indicators (depth + screen artifacts)
# #     if depth_result["likely_replay"]:
# #         reason_parts = []
# #         if depth_result["avg_depth_variance"] < 0.3:
# #             reason_parts.append("Low depth variance (flat face)")
# #         if depth_result["avg_relative_depth"] < 0.05:
# #             reason_parts.append("Low nose-to-cheek depth difference")
# #         if depth_result["moire_detected"]:
# #             reason_parts.append("Moiré pattern detected (screen)")
# #         if depth_result["edges_detected"]:
# #             reason_parts.append("Screen edges detected")

# #         return {
# #             "liveness": False,
# #             "confidence": 0.0,
# #             "frames_checked": frame_count,
# #             "blinks_detected": blink_count,
# #             "head_movement_score": round(head_score, 5),
# #             "mouth_motion_score": round(mouth_score, 5),
# #             "avg_glare": spoof["avg_glare"],
# #             "avg_texture_score": spoof["avg_texture_score"],
# #             "avg_depth_variance": depth_result["avg_depth_variance"],
# #             "avg_relative_depth": depth_result["avg_relative_depth"],
# #             "moire_detected": depth_result["moire_detected"],
# #             "edges_detected": depth_result["edges_detected"],
# #             "reason": " | ".join(reason_parts) or "Flat depth detected – likely screen replay"
# #         }

# #     # Texture-based spoof check
# #     if spoof["fake_detected"]:
# #         return {
# #             "liveness": False,
# #             "confidence": 0.0,
# #             "frames_checked": frame_count,
# #             "blinks_detected": blink_count,
# #             "head_movement_score": round(head_score, 5),
# #             "mouth_motion_score": round(mouth_score, 5),
# #             "avg_glare": spoof["avg_glare"],
# #             "avg_texture_score": spoof["avg_texture_score"],
# #             "avg_depth_variance": depth_result["avg_depth_variance"],
# #             "avg_relative_depth": depth_result["avg_relative_depth"],
# #             "moire_detected": depth_result["moire_detected"],
# #             "edges_detected": depth_result["edges_detected"],
# #             "reason": spoof["reason"]
# #         }

# #     # Motion-based checks
# #     if blink_count >= 2 and head_score > 0.01 and mouth_score > 0.005:
# #         return {
# #             "liveness": True,
# #             "confidence": 1.0,
# #             "frames_checked": frame_count,
# #             "blinks_detected": blink_count,
# #             "head_movement_score": round(head_score, 5),
# #             "mouth_motion_score": round(mouth_score, 5),
# #             "avg_glare": spoof["avg_glare"],
# #             "avg_texture_score": spoof["avg_texture_score"],
# #             "avg_depth_variance": depth_result["avg_depth_variance"],
# #             "avg_relative_depth": depth_result["avg_relative_depth"],
# #             "moire_detected": depth_result["moire_detected"],
# #             "edges_detected": depth_result["edges_detected"],
# #             "reason": "Blink + head + mouth movement + depth OK"
# #         }
    
# #     # Fallback
# #     elif blink_count >= 4 and spoof["avg_texture_score"] > 100 and not spoof["fake_detected"]:
# #         return {
# #             "liveness": True,
# #             "confidence": 0.8,
# #             "frames_checked": frame_count,
# #             "blinks_detected": blink_count,
# #             "head_movement_score": round(head_score, 5),
# #             "mouth_motion_score": round(mouth_score, 5),
# #             "avg_glare": spoof["avg_glare"],
# #             "avg_texture_score": spoof["avg_texture_score"],
# #             "avg_depth_variance": depth_result["avg_depth_variance"],
# #             "avg_relative_depth": depth_result["avg_relative_depth"],
# #             "moire_detected": depth_result["moire_detected"],
# #             "edges_detected": depth_result["edges_detected"],
# #             "reason": "High blink count + good texture (low spoof signals)"
# #         }

# #     # Fail case
# #     else:
# #         return {
# #             "liveness": False,
# #             "confidence": 0.0,
# #             "frames_checked": frame_count,
# #             "blinks_detected": blink_count,
# #             "head_movement_score": round(head_score, 5),
# #             "mouth_motion_score": round(mouth_score, 5),
# #             "avg_glare": spoof["avg_glare"],
# #             "avg_texture_score": spoof["avg_texture_score"],
# #             "avg_depth_variance": depth_result["avg_depth_variance"],
# #             "avg_relative_depth": depth_result["avg_relative_depth"],
# #             "moire_detected": depth_result["moire_detected"],
# #             "edges_detected": depth_result["edges_detected"],
# #             "reason": "Insufficient blink/head/mouth activity"
# #         }


# # import cv2
# # import numpy as np
# # import mediapipe as mp
# # from depth_analyzer_v2 import detect_depth_parallax  # New depth check

# # # from rppg_analyzer import extract_rppg_signal

# # from rppg_analyzer import analyze_rppg

# # # Landmarks
# # LEFT_EYE_LANDMARKS = [362, 385, 387, 263, 373, 380]
# # RIGHT_EYE_LANDMARKS = [33, 160, 158, 133, 153, 144]
# # MOUTH_LANDMARKS = [78, 308, 13, 14, 17, 0]
# # NOSE_TIP = 1

# # # Thresholds
# # CLOSED_EAR_THRESHOLD = 0.28
# # BLINK_CONSEC_FRAMES = 2

# # mp_face_mesh = mp.solutions.face_mesh


# # def calculate_ear(eye_landmarks, landmarks, width, height):
# #     def to_pixel(p): return np.array([p.x * width, p.y * height])
# #     points = [to_pixel(landmarks[i]) for i in eye_landmarks]
# #     A = np.linalg.norm(points[1] - points[5])
# #     B = np.linalg.norm(points[2] - points[4])
# #     C = np.linalg.norm(points[0] - points[3])
# #     return (A + B) / (2.0 * C)


# # def calculate_mouth_movement(mouth_coords):
# #     deltas = [np.linalg.norm(np.array(curr) - np.array(prev))
# #               for prev, curr in zip(mouth_coords[:-1], mouth_coords[1:])]
# #     return np.sum(deltas) / len(deltas) if deltas else 0.0


# # def estimate_head_movement(landmark_seq):
# #     if len(landmark_seq) < 2:
# #         return 0.0
# #     deltas = []
# #     for i in range(1, len(landmark_seq)):
# #         prev = landmark_seq[i - 1][NOSE_TIP]
# #         curr = landmark_seq[i][NOSE_TIP]
# #         deltas.append(np.linalg.norm(np.array(curr) - np.array(prev)))
# #     return np.mean(deltas)


# # def detect_texture_artifacts_and_glare(video_path):
# #     cap = cv2.VideoCapture(video_path)
# #     glare_scores = []
# #     texture_scores = []

# #     while cap.isOpened():
# #         ret, frame = cap.read()
# #         if not ret:
# #             break

# #         gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

# #         glare_score = np.sum(gray > 240) / gray.size
# #         glare_scores.append(glare_score)

# #         f = np.fft.fft2(gray)
# #         fshift = np.fft.fftshift(f)
# #         magnitude_spectrum = 20 * np.log(np.abs(fshift) + 1)
# #         center_area = magnitude_spectrum[
# #             gray.shape[0]//4:3*gray.shape[0]//4,
# #             gray.shape[1]//4:3*gray.shape[1]//4
# #         ]
# #         texture_score = np.mean(center_area)
# #         texture_scores.append(texture_score)

# #     cap.release()

# #     avg_glare = np.mean(glare_scores)
# #     avg_texture = np.mean(texture_scores)

# #     glare_fake = avg_glare > 0.01
# #     texture_fake = avg_texture < 20

# #     return {
# #         "avg_glare": round(avg_glare, 5),
# #         "avg_texture_score": round(avg_texture, 5),
# #         "fake_detected": glare_fake or texture_fake,
# #         "reason": "High glare or low texture" if (glare_fake or texture_fake) else "No spoofing detected"
# #     }


# # def detect_liveness(video_path):
# #     cap = cv2.VideoCapture(video_path)
# #     frame_count, blink_count, closed_eyes_frames = 0, 0, 0
# #     mouth_seq, landmark_seq = [], []

# #     with mp_face_mesh.FaceMesh(static_image_mode=False, max_num_faces=1, refine_landmarks=True) as face_mesh:
# #         while cap.isOpened():
# #             success, frame = cap.read()
# #             if not success:
# #                 break
# #             h, w = frame.shape[:2]
# #             rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
# #             results = face_mesh.process(rgb)

# #             if results.multi_face_landmarks:
# #                 landmarks = results.multi_face_landmarks[0].landmark
# #                 left_ear = calculate_ear(LEFT_EYE_LANDMARKS, landmarks, w, h)
# #                 right_ear = calculate_ear(RIGHT_EYE_LANDMARKS, landmarks, w, h)
# #                 ear_avg = (left_ear + right_ear) / 2.0

# #                 if ear_avg < CLOSED_EAR_THRESHOLD:
# #                     closed_eyes_frames += 1
# #                 else:
# #                     if closed_eyes_frames >= BLINK_CONSEC_FRAMES:
# #                         blink_count += 1
# #                     closed_eyes_frames = 0

# #                 mouth_center = np.mean([[landmarks[i].x, landmarks[i].y] for i in MOUTH_LANDMARKS], axis=0)
# #                 mouth_seq.append(mouth_center)
# #                 landmark_seq.append([(lm.x, lm.y, lm.z) for lm in landmarks])

# #             frame_count += 1

# #     cap.release()

    

# #     head_score = estimate_head_movement(landmark_seq)
# #     mouth_score = calculate_mouth_movement(mouth_seq)
# #     spoof = detect_texture_artifacts_and_glare(video_path)
# #     depth_result = detect_depth_parallax(video_path)

# #     # rppg_result = extract_rppg_signal(video_path)
# #     rppg_result = analyze_rppg(video_path)

# #     if rppg_result["rppg_detected"]:
# #         return {
# #             "liveness": True,
# #             "confidence": 1.0,
# #             "reason": f"Heartbeat detected ({rppg_result['heartbeat_bpm']} BPM, corr={rppg_result['avg_corr']})",
# #         }
# #     # Depth & motion-based decision
# #     if depth_result["likely_flat"]:
# #         return {
# #             "liveness": False,
# #             "confidence": 0.0,
# #             "frames_checked": frame_count,
# #             "blinks_detected": blink_count,
# #             "head_movement_score": round(head_score, 5),
# #             "mouth_motion_score": round(mouth_score, 5),
# #             "avg_glare": spoof["avg_glare"],
# #             "avg_texture_score": spoof["avg_texture_score"],
# #             "avg_depth_variance": depth_result["avg_depth_variance"],
# #             "avg_relative_depth": depth_result["avg_relative_depth"],
# #             "temporal_relative_variance": depth_result["temporal_relative_variance"],
# #             "reason": "Flat temporal depth/parallax detected"
# #         }

# #     # Texture spoof
# #     if spoof["fake_detected"]:
# #         return {
# #             "liveness": False,
# #             "confidence": 0.0,
# #             "frames_checked": frame_count,
# #             "blinks_detected": blink_count,
# #             "head_movement_score": round(head_score, 5),
# #             "mouth_motion_score": round(mouth_score, 5),
# #             "avg_glare": spoof["avg_glare"],
# #             "avg_texture_score": spoof["avg_texture_score"],
# #             "avg_depth_variance": depth_result["avg_depth_variance"],
# #             "avg_relative_depth": depth_result["avg_relative_depth"],
# #             "temporal_relative_variance": depth_result["temporal_relative_variance"],
# #             "reason": spoof["reason"]
# #         }

# #     # Liveness check
# #     if blink_count >= 2 and head_score > 0.01 and mouth_score > 0.005:
# #         return {
# #             "liveness": True,
# #             "confidence": 1.0,
# #             "frames_checked": frame_count,
# #             "blinks_detected": blink_count,
# #             "head_movement_score": round(head_score, 5),
# #             "mouth_motion_score": round(mouth_score, 5),
# #             "avg_glare": spoof["avg_glare"],
# #             "avg_texture_score": spoof["avg_texture_score"],
# #             "avg_depth_variance": depth_result["avg_depth_variance"],
# #             "avg_relative_depth": depth_result["avg_relative_depth"],
# #             "temporal_relative_variance": depth_result["temporal_relative_variance"],
# #             "reason": "Blink + head + mouth movement + depth OK"
# #         }

# #     return {
# #         "liveness": False,
# #         "confidence": 0.0,
# #         "frames_checked": frame_count,
# #         "blinks_detected": blink_count,
# #         "head_movement_score": round(head_score, 5),
# #         "mouth_motion_score": round(mouth_score, 5),
# #         "avg_glare": spoof["avg_glare"],
# #         "avg_texture_score": spoof["avg_texture_score"],
# #         "avg_depth_variance": depth_result["avg_depth_variance"],
# #         "avg_relative_depth": depth_result["avg_relative_depth"],
# #         "temporal_relative_variance": depth_result["temporal_relative_variance"],
# #         "reason": "Insufficient blink/head/mouth activity"
# #     }

# # import numpy as np

# # def debug_metrics(video_path):
# #     from rppg_analyzer import analyze_rppg
# #     rppg_result = analyze_rppg(video_path)

# #     # Convert numpy types to native Python types
# #     def convert_np_types(value):
# #         if isinstance(value, np.generic):  # np.float32, np.bool_, etc.
# #             return value.item()
# #         elif isinstance(value, dict):
# #             return {k: convert_np_types(v) for k, v in value.items()}
# #         elif isinstance(value, list):
# #             return [convert_np_types(v) for v in value]
# #         else:
# #             return value

# #     return {
# #         "rppg": convert_np_types(rppg_result)
# #     }


# import cv2
# import numpy as np
# import mediapipe as mp
# from depth_analyzer_v2 import detect_depth_parallax
# from rppg_analyzer import analyze_rppg

# LEFT_EYE_LANDMARKS = [362, 385, 387, 263, 373, 380]
# RIGHT_EYE_LANDMARKS = [33, 160, 158, 133, 153, 144]
# MOUTH_LANDMARKS = [78, 308, 13, 14, 17, 0]
# NOSE_TIP = 1

# CLOSED_EAR_THRESHOLD = 0.28
# BLINK_CONSEC_FRAMES = 2

# mp_face_mesh = mp.solutions.face_mesh


# def calculate_ear(eye_landmarks, landmarks, width, height):
#     def to_pixel(p): return np.array([p.x * width, p.y * height])
#     points = [to_pixel(landmarks[i]) for i in eye_landmarks]
#     A = np.linalg.norm(points[1] - points[5])
#     B = np.linalg.norm(points[2] - points[4])
#     C = np.linalg.norm(points[0] - points[3])
#     return (A + B) / (2.0 * C)


# def calculate_mouth_movement(mouth_coords):
#     deltas = [np.linalg.norm(np.array(curr) - np.array(prev))
#               for prev, curr in zip(mouth_coords[:-1], mouth_coords[1:])]
#     return np.sum(deltas) / len(deltas) if deltas else 0.0


# def estimate_head_movement(landmark_seq):
#     if len(landmark_seq) < 2:
#         return 0.0
#     deltas = []
#     for i in range(1, len(landmark_seq)):
#         prev = landmark_seq[i - 1][NOSE_TIP]
#         curr = landmark_seq[i][NOSE_TIP]
#         deltas.append(np.linalg.norm(np.array(curr) - np.array(prev)))
#     return np.mean(deltas)


# def detect_texture_artifacts_and_glare(video_path):
#     cap = cv2.VideoCapture(video_path)
#     glare_scores, texture_scores = [], []

#     while cap.isOpened():
#         ret, frame = cap.read()
#         if not ret:
#             break
#         gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
#         glare_score = np.sum(gray > 240) / gray.size
#         glare_scores.append(glare_score)
#         f = np.fft.fft2(gray)
#         fshift = np.fft.fftshift(f)
#         magnitude_spectrum = 20 * np.log(np.abs(fshift) + 1)
#         center_area = magnitude_spectrum[
#             gray.shape[0] // 4: 3 * gray.shape[0] // 4,
#             gray.shape[1] // 4: 3 * gray.shape[1] // 4
#         ]
#         texture_scores.append(np.mean(center_area))

#     cap.release()

#     avg_glare = np.mean(glare_scores) if glare_scores else 0
#     avg_texture = np.mean(texture_scores) if texture_scores else 0
#     glare_fake = avg_glare > 0.01
#     texture_fake = avg_texture < 20

#     return {
#         "avg_glare": round(avg_glare, 5),
#         "avg_texture_score": round(avg_texture, 5),
#         "fake_detected": glare_fake or texture_fake,
#         "reason": "High glare or low texture" if (glare_fake or texture_fake) else "No spoofing detected"
#     }


# def detect_liveness(video_path):
#     cap = cv2.VideoCapture(video_path)
#     frame_count, blink_count, closed_eyes_frames = 0, 0, 0
#     mouth_seq, landmark_seq = [], []

#     with mp_face_mesh.FaceMesh(static_image_mode=False, max_num_faces=1, refine_landmarks=True) as face_mesh:
#         while cap.isOpened():
#             success, frame = cap.read()
#             if not success:
#                 break
#             h, w = frame.shape[:2]
#             rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
#             results = face_mesh.process(rgb)

#             if results.multi_face_landmarks:
#                 landmarks = results.multi_face_landmarks[0].landmark
#                 left_ear = calculate_ear(LEFT_EYE_LANDMARKS, landmarks, w, h)
#                 right_ear = calculate_ear(RIGHT_EYE_LANDMARKS, landmarks, w, h)
#                 ear_avg = (left_ear + right_ear) / 2.0

#                 if ear_avg < CLOSED_EAR_THRESHOLD:
#                     closed_eyes_frames += 1
#                 else:
#                     if closed_eyes_frames >= BLINK_CONSEC_FRAMES:
#                         blink_count += 1
#                     closed_eyes_frames = 0

#                 mouth_center = np.mean([[landmarks[i].x, landmarks[i].y] for i in MOUTH_LANDMARKS], axis=0)
#                 mouth_seq.append(mouth_center)
#                 landmark_seq.append([(lm.x, lm.y, lm.z) for lm in landmarks])

#             frame_count += 1

#     cap.release()

#     head_score = estimate_head_movement(landmark_seq)
#     mouth_score = calculate_mouth_movement(mouth_seq)
#     spoof = detect_texture_artifacts_and_glare(video_path)
#     depth_result = detect_depth_parallax(video_path)
#     rppg_result = analyze_rppg(video_path)

#     # Weighted confidence scoring
#     confidence = 0.0
#     if rppg_result["rppg_detected"]:
#         confidence += 0.5
#     if blink_count >= 2:
#         confidence += 0.15
#     if head_score > 0.01:
#         confidence += 0.15
#     if mouth_score > 0.005:
#         confidence += 0.1
#     if not spoof["fake_detected"] and not depth_result["likely_flat"]:
#         confidence += 0.1

#     confidence = min(1.0, confidence)

#     return {
#         "liveness": confidence >= 0.5,
#         "confidence": round(confidence, 3),
#         "frames_checked": frame_count,
#         "blinks_detected": blink_count,
#         "head_movement_score": round(head_score, 5),
#         "mouth_motion_score": round(mouth_score, 5),
#         "avg_glare": spoof["avg_glare"],
#         "avg_texture_score": spoof["avg_texture_score"],
#         "depth_metrics": depth_result,
#         "rppg_metrics": rppg_result,
#         "final_reason": "Live subject" if confidence >= 0.5 else "Likely spoof/fake"
#     }





import cv2
import numpy as np
import mediapipe as mp


import sys, os
sys.path.append(os.path.dirname(__file__))

from depth_analyzer_v2 import detect_depth_parallax
from rppg_analyzer import analyze_rppg

# Landmarks
LEFT_EYE_LANDMARKS = [362, 385, 387, 263, 373, 380]
RIGHT_EYE_LANDMARKS = [33, 160, 158, 133, 153, 144]
MOUTH_LANDMARKS = [78, 308, 13, 14, 17, 0]
NOSE_TIP = 1

# Thresholds
CLOSED_EAR_THRESHOLD = 0.28
BLINK_CONSEC_FRAMES = 2

mp_face_mesh = mp.solutions.face_mesh


def calculate_ear(eye_landmarks, landmarks, width, height):
    def to_pixel(p): return np.array([p.x * width, p.y * height])
    points = [to_pixel(landmarks[i]) for i in eye_landmarks]
    A = np.linalg.norm(points[1] - points[5])
    B = np.linalg.norm(points[2] - points[4])
    C = np.linalg.norm(points[0] - points[3])
    return (A + B) / (2.0 * C)


def calculate_mouth_movement(mouth_coords):
    deltas = [np.linalg.norm(np.array(curr) - np.array(prev))
              for prev, curr in zip(mouth_coords[:-1], mouth_coords[1:])]
    return np.sum(deltas) / len(deltas) if deltas else 0.0


def estimate_head_movement(landmark_seq):
    if len(landmark_seq) < 2:
        return 0.0
    deltas = []
    for i in range(1, len(landmark_seq)):
        prev = landmark_seq[i - 1][NOSE_TIP]
        curr = landmark_seq[i][NOSE_TIP]
        deltas.append(np.linalg.norm(np.array(curr) - np.array(prev)))
    return np.mean(deltas)


def detect_texture_artifacts_and_glare(video_path):
    cap = cv2.VideoCapture(video_path)
    glare_scores = []
    texture_scores = []

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        glare_score = np.sum(gray > 240) / gray.size
        glare_scores.append(glare_score)

        f = np.fft.fft2(gray)
        fshift = np.fft.fftshift(f)
        magnitude_spectrum = 20 * np.log(np.abs(fshift) + 1)
        center_area = magnitude_spectrum[
            gray.shape[0]//4:3*gray.shape[0]//4,
            gray.shape[1]//4:3*gray.shape[1]//4
        ]
        texture_score = np.mean(center_area)
        texture_scores.append(texture_score)

    cap.release()

    avg_glare = np.mean(glare_scores)
    avg_texture = np.mean(texture_scores)

    glare_fake = avg_glare > 0.01
    texture_fake = avg_texture < 20

    return {
        "avg_glare": round(float(avg_glare), 5),
        "avg_texture_score": round(float(avg_texture), 5),
        "fake_detected": bool(glare_fake or texture_fake),
        "reason": "High glare or low texture" if (glare_fake or texture_fake) else "No spoofing detected"
    }


def convert_np_types(obj):
    """Recursively convert numpy types to Python native types."""
    if isinstance(obj, np.generic):
        return obj.item()
    elif isinstance(obj, dict):
        return {k: convert_np_types(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_np_types(v) for v in obj]
    return obj


def detect_liveness(video_path):
    cap = cv2.VideoCapture(video_path)
    frame_count, blink_count, closed_eyes_frames = 0, 0, 0
    mouth_seq, landmark_seq = [], []

    with mp_face_mesh.FaceMesh(static_image_mode=False, max_num_faces=1, refine_landmarks=True) as face_mesh:
        while cap.isOpened():
            success, frame = cap.read()
            if not success:
                break
            h, w = frame.shape[:2]
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = face_mesh.process(rgb)

            if results.multi_face_landmarks:
                landmarks = results.multi_face_landmarks[0].landmark
                left_ear = calculate_ear(LEFT_EYE_LANDMARKS, landmarks, w, h)
                right_ear = calculate_ear(RIGHT_EYE_LANDMARKS, landmarks, w, h)
                ear_avg = (left_ear + right_ear) / 2.0

                if ear_avg < CLOSED_EAR_THRESHOLD:
                    closed_eyes_frames += 1
                else:
                    if closed_eyes_frames >= BLINK_CONSEC_FRAMES:
                        blink_count += 1
                    closed_eyes_frames = 0

                mouth_center = np.mean([[landmarks[i].x, landmarks[i].y] for i in MOUTH_LANDMARKS], axis=0)
                mouth_seq.append(mouth_center)
                landmark_seq.append([(lm.x, lm.y, lm.z) for lm in landmarks])

            frame_count += 1

    cap.release()

    head_score = estimate_head_movement(landmark_seq)
    mouth_score = calculate_mouth_movement(mouth_seq)
    spoof = detect_texture_artifacts_and_glare(video_path)
    depth_result = detect_depth_parallax(video_path)
    rppg_result = analyze_rppg(video_path)

    # Decide liveness
    final_reason = ""
    confidence = 0.0

    if rppg_result["rppg_detected"]:
        confidence = 1.0
        final_reason = f"Heartbeat detected ({rppg_result['heartbeat_bpm']} BPM, corr={rppg_result['avg_corr']})"
    elif depth_result["likely_flat"]:
        confidence = 0.0
        final_reason = "Flat temporal depth/parallax detected"
    elif spoof["fake_detected"]:
        confidence = 0.0
        final_reason = spoof["reason"]
    elif blink_count >= 2 and head_score > 0.01 and mouth_score > 0.005:
        confidence = 1.0
        final_reason = "Blink + head + mouth movement + depth OK"
    else:
        confidence = 0.0
        final_reason = "Insufficient blink/head/mouth activity"

    result = {
        "liveness": confidence >= 0.5,
        "confidence": round(confidence, 3),
        "frames_checked": frame_count,
        "blinks_detected": blink_count,
        "head_movement_score": round(head_score, 5),
        "mouth_motion_score": round(mouth_score, 5),
        "texture_metrics": spoof,
        "depth_metrics": depth_result,
        "rppg_metrics": rppg_result,
        "final_reason": final_reason
    }

    return convert_np_types(result)


def debug_metrics(video_path):
    from rppg_analyzer import analyze_rppg
    rppg_result = analyze_rppg(video_path)

    # Convert numpy types to native Python types
    def convert_np_types(value):
        if isinstance(value, np.generic):  # np.float32, np.bool_, etc.
            return value.item()
        elif isinstance(value, dict):
            return {k: convert_np_types(v) for k, v in value.items()}
        elif isinstance(value, list):
            return [convert_np_types(v) for v in value]
        else:
            return value

    return {
        "rppg": convert_np_types(rppg_result)
    }