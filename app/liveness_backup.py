import cv2
import numpy as np
import mediapipe as mp

# Landmarks for eyes and mouth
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

        # Glare detection: bright pixel ratio
        glare_score = np.sum(gray > 240) / gray.size
        glare_scores.append(glare_score)

        # Texture detection using FFT (center spectrum)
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
    texture_fake = avg_texture < 20  # Tightened threshold for spoof

    return {
        "avg_glare": round(avg_glare, 5),
        "avg_texture_score": round(avg_texture, 5),
        "fake_detected": glare_fake or texture_fake,
        "reason": "Spoof indicators: High glare or low texture" if (glare_fake or texture_fake) else "No spoofing detected"
    }

def detect_liveness(video_path):
    cap = cv2.VideoCapture(video_path)
    frame_count, blink_count, closed_eyes_frames = 0, 0, 0
    ear_seq, mouth_seq, landmark_seq = [], [], []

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
                ear_seq.append(ear_avg)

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

    # Combine all signals — strict mode
    if spoof["fake_detected"]:
        return {
            "liveness": False,
            "confidence": 0.0,
            "frames_checked": frame_count,
            "blinks_detected": blink_count,
            "head_movement_score": round(head_score, 5),
            "mouth_motion_score": round(mouth_score, 5),
            "avg_glare": spoof["avg_glare"],
            "avg_texture_score": spoof["avg_texture_score"],
            "reason": spoof["reason"]
        }

    # Decision logic (tight)
    # if blink_count >= 2 and head_score > 0.01 and mouth_score > 0.005:
    #     return {
    #         "liveness": True,
    #         "confidence": 1.0,
    #         "frames_checked": frame_count,
    #         "blinks_detected": blink_count,
    #         "head_movement_score": round(head_score, 5),
    #         "mouth_motion_score": round(mouth_score, 5),
    #         "avg_glare": spoof["avg_glare"],
    #         "avg_texture_score": spoof["avg_texture_score"],
    #         "reason": "Blink + head + mouth movement detected"
    #     }
    # else:
    #     return {
    #         "liveness": False,
    #         "confidence": 0.0,
    #         "frames_checked": frame_count,
    #         "blinks_detected": blink_count,
    #         "head_movement_score": round(head_score, 5),
    #         "mouth_motion_score": round(mouth_score, 5),
    #         "avg_glare": spoof["avg_glare"],
    #         "avg_texture_score": spoof["avg_texture_score"],
    #         "reason": "Insufficient blink/head/mouth activity"
    #     }

    if blink_count >= 2 and head_score > 0.01 and mouth_score > 0.005:
        return {
            "liveness": True,
            "confidence": 1.0,
            "frames_checked": frame_count,
            "blinks_detected": blink_count,
            "head_movement_score": round(head_score, 5),
            "mouth_motion_score": round(mouth_score, 5),
            "avg_glare": spoof["avg_glare"],
            "avg_texture_score": spoof["avg_texture_score"],
            "reason": "Blink + head + mouth movement detected"
        }
    
    # ✅ Fallback: strong blink + texture + low spoof signs
    elif blink_count >= 4 and spoof["avg_texture_score"] > 100 and not spoof["fake_detected"]:
        return {
            "liveness": True,
            "confidence": 0.8,
            "frames_checked": frame_count,
            "blinks_detected": blink_count,
            "head_movement_score": round(head_score, 5),
            "mouth_motion_score": round(mouth_score, 5),
            "avg_glare": spoof["avg_glare"],
            "avg_texture_score": spoof["avg_texture_score"],
            "reason": "High blink count + good texture (low spoof signals)"
        }

    # Still fail
    else:
        return {
            "liveness": False,
            "confidence": 0.0,
            "frames_checked": frame_count,
            "blinks_detected": blink_count,
            "head_movement_score": round(head_score, 5),
            "mouth_motion_score": round(mouth_score, 5),
            "avg_glare": spoof["avg_glare"],
            "avg_texture_score": spoof["avg_texture_score"],
            "reason": "Insufficient blink/head/mouth activity"
        }
