# # # app/main.py
# # from fastapi import FastAPI, File, UploadFile
# # from liveness import detect_liveness, debug_metrics
# # import shutil, uuid, os

# # app = FastAPI()

# # @app.post("/liveness-check")
# # async def liveness_check(file: UploadFile = File(...)):
# #     # Save uploaded video
# #     filename = f"temp_{uuid.uuid4()}.mp4"
# #     with open(filename, "wb") as f:
# #         shutil.copyfileobj(file.file, f)

# #     result = detect_liveness(filename)
# #     os.remove(filename)
# #     return result

# # @app.post("/debug-metrics")
# # async def debug_check(file: UploadFile = File(...)):
# #     temp_path = f"temp_{file.filename}"
# #     with open(temp_path, "wb") as buffer:
# #         shutil.copyfileobj(file.file, buffer)
# #     result = debug_metrics(temp_path)
# #     os.remove(temp_path)
# #     return result


# # from fastapi import FastAPI, File, UploadFile
# # from fastapi.responses import JSONResponse
# # import tempfile
# # import shutil
# # from speech_analyzer import SpeechAnalyzer

# # app = FastAPI(title="Speech Analysis API")
# # analyzer = SpeechAnalyzer(model_size="medium")  # Change to "large" if needed

# # @app.post("/speech-analysis")
# # async def speech_analysis(file: UploadFile = File(...)):
# #     try:
# #         # Save uploaded video temporarily
# #         temp_video = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
# #         with open(temp_video.name, "wb") as buffer:
# #             shutil.copyfileobj(file.file, buffer)

# #         # Analyze speech
# #         result = analyzer.analyze_speech(temp_video.name)
# #         return JSONResponse(content=result)
# #     except Exception as e:
# #         return JSONResponse(content={"error": str(e)}, status_code=500)

# from fastapi import FastAPI, File, UploadFile
# from fastapi.responses import JSONResponse
# import shutil, uuid, os, tempfile

# # Import modules
# from app.liveness import detect_liveness, debug_metrics
# from app.speech_analyzer import SpeechAnalyzer
# from app.face_doc_matcher import match_video_and_document

# # Initialize FastAPI app
# app = FastAPI(title="EKYC Analysis API")

# # Initialize speech analyzer
# analyzer = SpeechAnalyzer(model_size="medium")  # Change to "large" if needed


# # -------------------- LIVENESS CHECK --------------------
# @app.post("/liveness-check")
# async def liveness_check(file: UploadFile = File(...)):
#     filename = f"temp_{uuid.uuid4()}.mp4"
#     with open(filename, "wb") as f:
#         shutil.copyfileobj(file.file, f)

#     result = detect_liveness(filename)
#     os.remove(filename)
#     return result


# # -------------------- DEBUG METRICS --------------------
# @app.post("/debug-metrics")
# async def debug_check(file: UploadFile = File(...)):
#     temp_path = f"temp_{file.filename}"
#     with open(temp_path, "wb") as buffer:
#         shutil.copyfileobj(file.file, buffer)
#     result = debug_metrics(temp_path)
#     os.remove(temp_path)
#     return result


# # -------------------- SPEECH ANALYSIS --------------------
# @app.post("/speech-analysis")
# async def speech_analysis(file: UploadFile = File(...)):
#     try:
#         temp_video = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
#         with open(temp_video.name, "wb") as buffer:
#             shutil.copyfileobj(file.file, buffer)

#         result = analyzer.analyze_speech(temp_video.name)
#         os.remove(temp_video.name)
#         return JSONResponse(content=result)
#     except Exception as e:
#         return JSONResponse(content={"error": str(e)}, status_code=500)


# # -------------------- FACE MATCH --------------------
# @app.post("/face-match")
# async def face_match(video: UploadFile = File(...), document: UploadFile = File(...)):
#     try:
#         # Save video temporarily
#         video_temp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
#         shutil.copyfileobj(video.file, video_temp)
#         video_temp.close()

#         # Save document image temporarily
#         doc_temp = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
#         shutil.copyfileobj(document.file, doc_temp)
#         doc_temp.close()

#         # Run face match analysis
#         results = match_video_and_document(video_temp.name, doc_temp.name)

#         # Cleanup
#         os.remove(video_temp.name)
#         os.remove(doc_temp.name)

#         return JSONResponse(content=results)

#     except Exception as e:
#         return JSONResponse(content={"error": str(e)}, status_code=500)
    

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse
import shutil, uuid, os, tempfile

# Import modules
from app.liveness import detect_liveness, debug_metrics
from app.speech_analyzer import SpeechAnalyzer
# from app.face_doc_matcher import match_video_and_document


from typing import Optional, List, Dict, Tuple
from pydantic import BaseModel, Field
from math import radians, sin, cos, asin, sqrt
import time, json





app = FastAPI(title="EKYC Analysis API")

# Initialize speech analyzer
analyzer = SpeechAnalyzer(model_size="medium")  # Can change to "large" if needed


# --- Config ---
GEOFENCE_BUFFER_M = int(os.getenv("GEOFENCE_BUFFER_M", "50"))   # hysteresis buffer
MAX_SPEED_MPS     = float(os.getenv("MAX_SPEED_MPS", "100"))    # anti-teleport (~360km/h)
FENCES_JSON       = os.getenv("GEOFENCE_FILE", "./geofences.json")

# Default fence (Lucknow) for demo; replace in prod or set via /geofences
DEFAULT_FENCES = [
    {"name": "Customer Address (Lucknow)", "center": {"lat": 26.8467, "lng": 80.9462}, "radius_m": 15000}
]

# --- Models ---
class Coordinates(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)

class GeoFence(BaseModel):
    name: str = "default"
    center: Coordinates
    radius_m: int = Field(..., gt=0)

class GeoPing(BaseModel):
    session_id: str
    coords: Coordinates
    accuracy_m: Optional[float] = None
    device: Optional[str] = None          # UA / device model
    integrity_ok: Optional[bool] = None   # SafetyNet/DeviceCheck result
    ts: int = Field(default_factory=lambda: int(time.time()))

# --- Persistence (simple file for demo) ---
def _load_fences() -> List[GeoFence]:
    try:
        if os.path.exists(FENCES_JSON):
            with open(FENCES_JSON, "r", encoding="utf-8") as f:
                data = json.load(f)
                return [GeoFence(**d) for d in data]
    except Exception:
        pass
    return [GeoFence(**f) for f in DEFAULT_FENCES]

def _save_fences(fences: List[GeoFence]) -> None:
    try:
        with open(FENCES_JSON, "w", encoding="utf-8") as f:
            json.dump([f.model_dump() for f in fences], f, indent=2)
    except Exception:
        pass

FENCES: List[GeoFence] = _load_fences()
_PINGS: Dict[str, List[dict]] = {}  # in-memory ping log by session

# --- Helpers ---
def haversine_m(a: Coordinates, b: Coordinates) -> float:
    R = 6371000.0
    lat1, lon1, lat2, lon2 = map(radians, [a.lat, a.lng, b.lat, b.lng])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = sin(dlat/2)**2 + cos(lat1)*cos(lat2)*sin(dlon/2)**2
    return 2 * R * asin(sqrt(h))

def nearest_fence(pt: Coordinates, fences: List[GeoFence]) -> Tuple[GeoFence, float]:
    best, best_d = None, float("inf")
    for f in fences:
        d = haversine_m(pt, f.center)
        if d < best_d:
            best, best_d = f, d
    return best, best_d

def classify(distance_m: float, radius_m: int, accuracy_m: Optional[float]) -> str:
    # accuracy-aware, with buffer to avoid boundary flip-flops
    if accuracy_m and accuracy_m > radius_m:
        return "inaccurate"
    if distance_m <= max(0, radius_m - GEOFENCE_BUFFER_M):
        return "inside"
    if distance_m >= radius_m + GEOFENCE_BUFFER_M:
        return "outside"
    return "near"  # gray zone → review


# -------------------- LIVENESS CHECK --------------------
@app.post("/liveness-check")
async def liveness_check(file: UploadFile = File(...)):
    filename = f"temp_{uuid.uuid4()}.mp4"
    with open(filename, "wb") as f:
        shutil.copyfileobj(file.file, f)

    if not os.path.exists(filename):
        return JSONResponse(content={"error": "Failed to save uploaded video."}, status_code=400)

    try:
        result = detect_liveness(filename)
        return result
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)
    finally:
        if os.path.exists(filename):
            os.remove(filename)


# -------------------- DEBUG METRICS --------------------
@app.post("/debug-metrics")
async def debug_check(file: UploadFile = File(...)):
    temp_path = f"temp_{file.filename}"
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    if not os.path.exists(temp_path):
        return JSONResponse(content={"error": "Failed to save uploaded video."}, status_code=400)

    try:
        result = debug_metrics(temp_path)
        return result
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


analyzer = SpeechAnalyzer(model_size=os.getenv("WHISPER_MODEL", "small"))
# -------------------- SPEECH ANALYSIS --------------------
# @app.post("/speech-analysis")
# async def speech_analysis(file: UploadFile = File(...)):
#     try:
#         temp_video = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
#         with open(temp_video.name, "wb") as buffer:
#             shutil.copyfileobj(file.file, buffer)

#         if not os.path.exists(temp_video.name):
#             return JSONResponse(content={"error": "Failed to save uploaded video."}, status_code=400)

#         result = analyzer.analyze_speech(temp_video.name)
#         return JSONResponse(content=result)
#     except Exception as e:
#         return JSONResponse(content={"error": str(e)}, status_code=500)
#     finally:
#         if os.path.exists(temp_video.name):
#             os.remove(temp_video.name)

@app.post("/speech-analysis")
async def speech_analysis(file: UploadFile = File(...)):
    temp_path = None
    try:
        # Create a closed path (no open handle) and write once.
        fd, temp_path = tempfile.mkstemp(suffix=".mp4")
        os.close(fd)  # close the OS fd immediately (important on Windows)
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        # make sure the upload file is closed too
        try:
            file.file.close()
        except Exception:
            pass

        # Run analysis (must also close any internal resources; see next section)
        result = analyzer.analyze_speech(temp_path)
        return JSONResponse(content=result)

    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)

    finally:
        if temp_path and os.path.exists(temp_path):
            # Retry deletion briefly in case another lib releases handle a beat later
            import time
            for _ in range(6):  # up to ~3s total
                try:
                    os.remove(temp_path)
                    break
                except PermissionError:
                    time.sleep(0.5)


# -------------------- FACE MATCH --------------------
# @app.post("/face-match")
# async def face_match(video: UploadFile = File(...), document: UploadFile = File(...)):
#     try:
#         # Save video
#         video_temp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
#         shutil.copyfileobj(video.file, video_temp)
#         video_temp.close()

#         # Save document
#         doc_temp = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
#         shutil.copyfileobj(document.file, doc_temp)
#         doc_temp.close()

#         print(f"[DEBUG] Video saved at: {video_temp.name}")
#         print(f"[DEBUG] Document saved at: {doc_temp.name}")

#         if not os.path.exists(video_temp.name) or not os.path.exists(doc_temp.name):
#             return JSONResponse(content={"error": "Uploaded files could not be saved."}, status_code=400)

#         # Run analysis
#         results = match_video_and_document(video_temp.name, doc_temp.name)
#         return JSONResponse(content=results)

#     except Exception as e:
#         return JSONResponse(content={"error": str(e)}, status_code=500)
#     finally:
#         if os.path.exists(video_temp.name):
#             os.remove(video_temp.name)
#         if os.path.exists(doc_temp.name):
#             os.remove(doc_temp.name)



@app.get("/geofences")
def get_geofences():
    return [f.model_dump() for f in FENCES]

@app.post("/geofences")
def set_geofences(fences: List[GeoFence]):
    global FENCES
    FENCES = fences
    _save_fences(FENCES)
    return {"updated": True, "count": len(FENCES)}

@app.post("/record/authorize")
def record_authorize(ping: GeoPing):
    # basic integrity gating
    if ping.integrity_ok is False:
        return {"allowed": False, "reason": "integrity_fail"}

    fence, dist = nearest_fence(ping.coords, FENCES)
    verdict = classify(dist, fence.radius_m, ping.accuracy_m)
    allowed = verdict == "inside"  # you can allow "near" as soft-pass if desired
    return {
        "allowed": allowed,
        "verdict": verdict,              # inside | near | outside | inaccurate
        "distance_m": round(dist, 2),
        "fence": fence.model_dump(),
    }

@app.post("/record/ping")
def record_ping(ping: GeoPing):
    arr = _PINGS.setdefault(ping.session_id, [])
    arr.append(ping.model_dump())

    # Anti-teleport / speed sanity
    if len(arr) >= 2:
        a, b = arr[-2], arr[-1]
        dt = max(1, b["ts"] - a["ts"])
        dist = haversine_m(Coordinates(**a["coords"]), Coordinates(**b["coords"]))
        speed = dist / dt
        if speed > MAX_SPEED_MPS:
            return {"ok": False, "reason": "unrealistic_movement", "speed_mps": round(speed, 2)}

    fence, dist = nearest_fence(ping.coords, FENCES)
    verdict = classify(dist, fence.radius_m, ping.accuracy_m)
    return {"ok": True, "verdict": verdict, "distance_m": round(dist, 2)}

@app.post("/record/finish")
def record_finish(ping: GeoPing):
    fence, dist = nearest_fence(ping.coords, FENCES)
    verdict = classify(dist, fence.radius_m, ping.accuracy_m)
    # You can persist a final geo decision here (DB), and also push into your risk engine
    return {
        "final": True,
        "verdict": verdict,
        "distance_m": round(dist, 2),
        "fence": fence.model_dump(),
        "session_id": ping.session_id,
    }



# from fastapi import FastAPI, File, UploadFile, HTTPException, Form, BackgroundTasks
# from fastapi.responses import JSONResponse
# from fastapi.middleware.cors import CORSMiddleware
# import cv2
# import numpy as np
# import logging
# from typing import List, Dict, Any, Optional
# import base64
# import io
# from PIL import Image
# import asyncio
# import aiofiles
# import hashlib
# from datetime import datetime
# import json
# import uuid
# from pathlib import Path
# import os
# import tempfile
# from pydantic import BaseModel

# # Import our custom modules
# from app.face_doc_matcher import FaceMatchingService, DocumentProcessor, VideoProcessor, LivenessDetector

# # Configure logging
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)

# # # Initialize FastAPI app
# # app = FastAPI(
# #     title="eKYC Fraud Detection API",
# #     version="2.0.0",
# #     description="Industry-level eKYC system with face matching, liveness detection, and document verification"
# # )

# # Add CORS middleware
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],  # Configure this for production
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# # Initialize services
# face_matcher = FaceMatchingService(tolerance=0.4)
# doc_processor = DocumentProcessor()
# video_processor = VideoProcessor()

# # Pydantic models for responses
# class LivenessResult(BaseModel):
#     is_live: bool
#     confidence: float
#     confidence_level: str
#     blink_count: int
#     movement_score: float
#     checks_passed: int
#     total_checks: int

# class FaceMatchResult(BaseModel):
#     match: bool
#     similarity: float
#     confidence: str
#     confidence_score: float
#     video_face_detected: bool
#     document_face_detected: bool

# class DocumentAnalysis(BaseModel):
#     document_type: str
#     extracted_text: str
#     document_numbers: List[str]
#     face_extracted: bool
#     ocr_confidence: float

# class VerificationResponse(BaseModel):
#     verification_id: str
#     timestamp: str
#     liveness_detection: Dict[str, Any]
#     face_matching: Dict[str, Any]
#     document_analysis: Dict[str, Any]
#     document_comparison: Optional[Dict[str, Any]]
#     overall_verification: Dict[str, Any]

# # Utility functions
# async def save_upload_file(upload_file: UploadFile, destination: str) -> None:
#     """Save uploaded file to destination"""
#     try:
#         async with aiofiles.open(destination, 'wb') as f:
#             content = await upload_file.read()
#             await f.write(content)
#     except Exception as e:
#         logger.error(f"Error saving file {destination}: {e}")
#         raise HTTPException(status_code=500, detail=f"Error saving file: {str(e)}")

# def calculate_text_similarity(text1: str, text2: str) -> float:
#     """Calculate similarity between two text strings"""
#     words1 = set(text1.lower().split())
#     words2 = set(text2.lower().split())
    
#     if not words1 and not words2:
#         return 1.0
#     if not words1 or not words2:
#         return 0.0
        
#     intersection = words1.intersection(words2)
#     union = words1.union(words2)
    
#     return len(intersection) / len(union)

# def calculate_overall_verification(liveness_result: Dict, face_match_result: Dict, ref_doc_match: Optional[Dict]) -> bool:
#     """Calculate overall verification status"""
#     checks_passed = 0
#     total_checks = 0
    
#     # Liveness check (weight: 2)
#     total_checks += 2
#     if liveness_result and liveness_result.get('is_live', False):
#         if liveness_result.get('confidence', 0) >= 70:
#             checks_passed += 2
#         elif liveness_result.get('confidence', 0) >= 50:
#             checks_passed += 1
    
#     # Face matching check (weight: 3)
#     total_checks += 3
#     if face_match_result and face_match_result.get('match', False):
#         similarity = face_match_result.get('similarity', 0)
#         if similarity >= 0.8:
#             checks_passed += 3
#         elif similarity >= 0.7:
#             checks_passed += 2
#         elif similarity >= 0.6:
#             checks_passed += 1
    
#     # Document comparison check (weight: 1)
#     if ref_doc_match:
#         total_checks += 1
#         if ref_doc_match.get('numbers_match', False) and ref_doc_match.get('text_similarity', 0) > 0.5:
#             checks_passed += 1
    
#     # Need at least 70% of weighted checks to pass
#     return checks_passed >= (total_checks * 0.7)

# def calculate_risk_score(liveness_result: Dict, face_match_result: Dict, ref_doc_match: Optional[Dict]) -> float:
#     """Calculate risk score (0-100, lower is better)"""
#     risk_score = 0.0
    
#     # Liveness risk (max 40 points)
#     if not liveness_result or not liveness_result.get('is_live', False):
#         risk_score += 40
#     else:
#         confidence = liveness_result.get('confidence', 0)
#         risk_score += max(0, 30 - (confidence * 0.3))
    
#     # Face matching risk (max 45 points)
#     if not face_match_result or not face_match_result.get('match', False):
#         risk_score += 45
#     else:
#         similarity = face_match_result.get('similarity', 0)
#         risk_score += max(0, 35 - (similarity * 35))
    
#     # Document comparison risk (max 15 points)
#     if ref_doc_match:
#         if not ref_doc_match.get('numbers_match', False):
#             risk_score += 10
#         if ref_doc_match.get('text_similarity', 0) < 0.5:
#             risk_score += 5
    
#     return min(100.0, max(0.0, risk_score))

# def generate_recommendations(liveness_result: Dict, face_match_result: Dict, ref_doc_match: Optional[Dict]) -> List[str]:
#     """Generate actionable recommendations based on verification results"""
#     recommendations = []
    
#     # Liveness recommendations
#     if not liveness_result or not liveness_result.get('is_live', False):
#         if liveness_result:
#             if liveness_result.get('blink_count', 0) < 2:
#                 recommendations.append("Insufficient blinks detected - ask user to blink naturally during recording")
#             if liveness_result.get('movement_score', 0) < 20:
#                 recommendations.append("Limited face movement - request slight head movements during verification")
#             if liveness_result.get('average_quality', 0) < 100:
#                 recommendations.append("Poor video quality - ensure good lighting and stable camera")
#         else:
#             recommendations.append("Liveness detection failed - request new video with clear face visibility")
    
#     # Face matching recommendations
#     if not face_match_result or face_match_result.get('similarity', 0) < 0.7:
#         recommendations.append("Low face similarity - verify document photo clarity and user identity")
#         if face_match_result and face_match_result.get('similarity', 0) < 0.5:
#             recommendations.append("Very low face match - manual review required")
    
#     # Document recommendations
#     if ref_doc_match:
#         if not ref_doc_match.get('numbers_match', False):
#             recommendations.append("Document numbers don't match - verify document authenticity")
#         if ref_doc_match.get('text_similarity', 0) < 0.3:
#             recommendations.append("Significant text differences between documents - manual verification needed")
    
#     if not recommendations:
#         recommendations.append("All verification checks passed successfully")
    
#     return recommendations

# # API Endpoints

# @app.post("/verify-face-match", response_model=Dict[str, Any])
# async def verify_face_match(
#     video_file: UploadFile = File(..., description="Video file for face extraction"),
#     document_file: UploadFile = File(..., description="Identity document with photo")
# ):
#     """
#     Face matching between video and document photo
#     """
#     temp_files = []
    
#     try:
#         # Validate file types
#         if not video_file.content_type.startswith('video/'):
#             raise HTTPException(status_code=400, detail="Invalid video file format")
        
#         if not document_file.content_type.startswith('image/'):
#             raise HTTPException(status_code=400, detail="Invalid document image format")
        
#         # Create temporary files
#         video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
#         doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
#         temp_files.extend([video_path, doc_path])
        
#         # Save files
#         await save_upload_file(video_file, video_path)
#         await save_upload_file(document_file, doc_path)
        
#         # Process video
#         frames, error = video_processor.extract_frames_from_video(video_path)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Video processing failed: {error}")
        
#         # Get best frame
#         best_frame, frame_index = video_processor.get_best_frame(frames)
#         if best_frame is None:
#             raise HTTPException(status_code=400, detail="No suitable face found in video")
        
#         # Extract face encoding from video
#         video_encoding, error = face_matcher.extract_face_encodings(best_frame)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Video face extraction failed: {error}")
        
#         # Process document
#         doc_image = cv2.imread(doc_path)
#         if doc_image is None:
#             raise HTTPException(status_code=400, detail="Could not read document image")
        
#         # Extract face from document
#         doc_face, error = doc_processor.extract_face_from_document(doc_image)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Document face extraction failed: {error}")
        
#         # Extract face encoding from document
#         doc_encoding, error = face_matcher.extract_face_encodings(doc_face)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Document face encoding failed: {error}")
        
#         # Compare faces
#         match_result = face_matcher.compare_faces(video_encoding, doc_encoding)
        
#         result = {
#             "verification_id": str(uuid.uuid4()),
#             "timestamp": datetime.now().isoformat(),
#             "face_matching": {
#                 "match": match_result["match"],
#                 "similarity": match_result["similarity"],
#                 "cosine_similarity": match_result["cosine_similarity"],
#                 "distance": match_result["distance"],
#                 "confidence": match_result["confidence"],
#                 "confidence_score": match_result["confidence_score"],
#                 "video_face_detected": True,
#                 "document_face_detected": True,
#                 "selected_frame_index": frame_index
#             },
#             "processing_info": {
#                 "total_frames_processed": len(frames),
#                 "video_duration_estimate": len(frames) / 30,  # Assuming 30fps
#                 "document_processed": True
#             }
#         }
        
#         return result
        
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Face matching verification error: {e}")
#         raise HTTPException(status_code=500, detail=f"Face matching failed: {str(e)}")
    
#     finally:
#         # Cleanup temporary files
#         for temp_file in temp_files:
#             try:
#                 if os.path.exists(temp_file):
#                     os.remove(temp_file)
#             except Exception as e:
#                 logger.warning(f"Could not remove temp file {temp_file}: {e}")

# @app.post("/verify-document-match", response_model=Dict[str, Any])
# async def verify_document_match(
#     video_document: UploadFile = File(..., description="Document shown in video"),
#     reference_document: UploadFile = File(..., description="Reference document file")
# ):
#     """
#     Compare documents shown in video vs reference document
#     """
#     temp_files = []
    
#     try:
#         # Validate file types
#         if not video_document.content_type.startswith('image/'):
#             raise HTTPException(status_code=400, detail="Invalid video document format")
        
#         if not reference_document.content_type.startswith('image/'):
#             raise HTTPException(status_code=400, detail="Invalid reference document format")
        
#         # Create temporary files
#         video_doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
#         ref_doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
#         temp_files.extend([video_doc_path, ref_doc_path])
        
#         # Save files
#         await save_upload_file(video_document, video_doc_path)
#         await save_upload_file(reference_document, ref_doc_path)
        
#         # Process video document
#         video_doc_image = cv2.imread(video_doc_path)
#         video_doc_text, video_ocr_results = doc_processor.extract_text_from_image(video_doc_image)
#         video_doc_type = doc_processor.identify_document_type(video_doc_text)
#         video_doc_numbers = doc_processor.validate_document_number(video_doc_text, video_doc_type)
        
#         # Process reference document
#         ref_doc_image = cv2.imread(ref_doc_path)
#         ref_doc_text, ref_ocr_results = doc_processor.extract_text_from_image(ref_doc_image)
#         ref_doc_type = doc_processor.identify_document_type(ref_doc_text)
#         ref_doc_numbers = doc_processor.validate_document_number(ref_doc_text, ref_doc_type)
        
#         # Compare documents
#         text_similarity = calculate_text_similarity(video_doc_text, ref_doc_text)
#         numbers_match = bool(set(video_doc_numbers) & set(ref_doc_numbers)) if video_doc_numbers and ref_doc_numbers else False
#         type_match = video_doc_type == ref_doc_type and video_doc_type != 'unknown'
        
#         # Calculate overall document similarity
#         overall_similarity = self._calculate_document_similarity(
#             text_similarity, numbers_match, type_match, video_ocr_results, ref_ocr_results
#         )
        
#         result = {
#             "verification_id": str(uuid.uuid4()),
#             "timestamp": datetime.now().isoformat(),
#             "video_document": {
#                 "document_type": video_doc_type,
#                 "extracted_text": video_doc_text[:500],
#                 "document_numbers": video_doc_numbers,
#                 "ocr_confidence": sum([r[2] for r in video_ocr_results]) / len(video_ocr_results) if video_ocr_results else 0
#             },
#             "reference_document": {
#                 "document_type": ref_doc_type,
#                 "extracted_text": ref_doc_text[:500],
#                 "document_numbers": ref_doc_numbers,
#                 "ocr_confidence": sum([r[2] for r in ref_ocr_results]) / len(ref_ocr_results) if ref_ocr_results else 0
#             },
#             "comparison_result": {
#                 "documents_match": overall_similarity > 0.7,
#                 "text_similarity": text_similarity,
#                 "numbers_match": numbers_match,
#                 "document_types_match": type_match,
#                 "overall_similarity": overall_similarity,
#                 "matching_numbers": list(set(video_doc_numbers) & set(ref_doc_numbers)),
#                 "confidence_level": self._get_similarity_confidence_level(overall_similarity)
#             }
#         }
        
#         return result
        
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Document matching error: {e}")
#         raise HTTPException(status_code=500, detail=f"Document matching failed: {str(e)}")
    
#     finally:
#         # Cleanup temporary files
#         for temp_file in temp_files:
#             try:
#                 if os.path.exists(temp_file):
#                     os.remove(temp_file)
#             except Exception as e:
#                 logger.warning(f"Could not remove temp file {temp_file}: {e}")

# @app.post("/complete-verification", response_model=Dict[str, Any])
# async def complete_verification(
#     video_file: UploadFile = File(..., description="Video file for liveness and face verification"),
#     document_file: UploadFile = File(..., description="Identity document with photo"),
#     reference_document: Optional[UploadFile] = File(None, description="Optional reference document for comparison")
# ):
#     """
#     Complete eKYC verification pipeline
#     - Video liveness detection
#     - Face matching between video and document
#     - Document analysis and validation
#     - Optional document comparison
#     """
#     temp_files = []
    
#     try:
#         # Validate file types
#         if not video_file.content_type.startswith('video/'):
#             raise HTTPException(status_code=400, detail="Invalid video file format")
        
#         if not document_file.content_type.startswith('image/'):
#             raise HTTPException(status_code=400, detail="Invalid document image format")
        
#         # Create temporary files
#         video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
#         doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
#         temp_files.extend([video_path, doc_path])
        
#         # Save uploaded files
#         await save_upload_file(video_file, video_path)
#         await save_upload_file(document_file, doc_path)
        
#         logger.info(f"Processing verification for files: {video_file.filename}, {document_file.filename}")
        
#         # Step 1: Process video for liveness and face extraction
#         frames, error = video_processor.extract_frames_from_video(video_path)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Video processing failed: {error}")
        
#         # Perform liveness detection
#         liveness_result, error = video_processor.detect_liveness(frames)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Liveness detection failed: {error}")
        
#         # Get best frame for face matching
#         best_frame, frame_index = video_processor.get_best_frame(frames)
#         if best_frame is None:
#             raise HTTPException(status_code=400, detail="No suitable frame found in video")
        
#         # Extract face encoding from video
#         video_encoding, error = face_matcher.extract_face_encodings(best_frame)
#         video_face_detected = video_encoding is not None
        
#         # Step 2: Process document
#         doc_image = cv2.imread(doc_path)
#         if doc_image is None:
#             raise HTTPException(status_code=400, detail="Could not read document image")
        
#         # Extract text from document
#         doc_text, ocr_results = doc_processor.extract_text_from_image(doc_image)
#         doc_type = doc_processor.identify_document_type(doc_text)
#         doc_numbers = doc_processor.validate_document_number(doc_text, doc_type)
        
#         # Extract face from document
#         doc_face, error = doc_processor.extract_face_from_document(doc_image)
#         doc_encoding = None
#         doc_face_detected = False
        
#         if doc_face is not None:
#             doc_encoding, error = face_matcher.extract_face_encodings(doc_face)
#             doc_face_detected = doc_encoding is not None
        
#         # Step 3: Compare faces
#         face_match_result = None
#         if video_face_detected and doc_face_detected:
#             face_match_result = face_matcher.compare_faces(video_encoding, doc_encoding)
#         else:
#             face_match_result = {
#                 "match": False,
#                 "similarity": 0.0,
#                 "cosine_similarity": 0.0,
#                 "distance": 1.0,
#                 "confidence": "N/A",
#                 "confidence_score": 0.0
#             }
        
#         # Step 4: Process reference document (if provided)
#         ref_doc_match = None
#         if reference_document:
#             if not reference_document.content_type.startswith('image/'):
#                 raise HTTPException(status_code=400, detail="Invalid reference document format")
            
#             ref_doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
#             temp_files.append(ref_doc_path)
            
#             await save_upload_file(reference_document, ref_doc_path)
            
#             ref_doc_image = cv2.imread(ref_doc_path)
#             ref_doc_text, ref_ocr_results = doc_processor.extract_text_from_image(ref_doc_image)
#             ref_doc_type = doc_processor.identify_document_type(ref_doc_text)
#             ref_doc_numbers = doc_processor.validate_document_number(ref_doc_text, ref_doc_type)
            
#             # Compare documents
#             text_similarity = calculate_text_similarity(doc_text, ref_doc_text)
#             numbers_match = bool(set(doc_numbers) & set(ref_doc_numbers)) if doc_numbers and ref_doc_numbers else False
            
#             ref_doc_match = {
#                 "text_similarity": text_similarity,
#                 "numbers_match": numbers_match,
#                 "document_types_match": doc_type == ref_doc_type,
#                 "extracted_numbers_video": doc_numbers,
#                 "extracted_numbers_reference": ref_doc_numbers,
#                 "matching_numbers": list(set(doc_numbers) & set(ref_doc_numbers)),
#                 "overall_similarity": self._calculate_document_similarity(
#                     text_similarity, numbers_match, doc_type == ref_doc_type, ocr_results, ref_ocr_results
#                 )
#             }
        
#         # Step 5: Calculate overall verification results
#         overall_passed = calculate_overall_verification(liveness_result, face_match_result, ref_doc_match)
#         risk_score = calculate_risk_score(liveness_result, face_match_result, ref_doc_match)
#         recommendations = generate_recommendations(liveness_result, face_match_result, ref_doc_match)
        
#         # Compile final result
#         verification_result = {
#             "verification_id": str(uuid.uuid4()),
#             "timestamp": datetime.now().isoformat(),
#             "status": "completed",
#             "liveness_detection": liveness_result,
#             "face_matching": {
#                 "video_face_detected": video_face_detected,
#                 "document_face_detected": doc_face_detected,
#                 "faces_match": face_match_result["match"],
#                 "similarity_score": face_match_result["similarity"],
#                 "cosine_similarity": face_match_result["cosine_similarity"],
#                 "confidence": face_match_result["confidence"],
#                 "confidence_score": face_match_result["confidence_score"],
#                 "selected_frame_index": frame_index
#             },
#             "document_analysis": {
#                 "document_type": doc_type,
#                 "extracted_text": doc_text[:500],  # Limit for response size
#                 "document_numbers": doc_numbers,
#                 "face_extracted_from_document": doc_face_detected,
#                 "ocr_confidence": sum([result[2] for result in ocr_results]) / len(ocr_results) if ocr_results else 0,
#                 "text_regions_found": len(ocr_results)
#             },
#             "document_comparison": ref_doc_match,
#             "overall_verification": {
#                 "verification_passed": overall_passed,
#                 "risk_score": risk_score,
#                 "risk_level": self._get_risk_level(risk_score),
#                 "recommendations": recommendations,
#                 "summary": self._generate_verification_summary(overall_passed, risk_score, liveness_result, face_match_result)
#             },
#             "processing_metadata": {
#                 "total_frames_analyzed": len(frames),
#                 "processing_time_estimate": "< 30 seconds",
#                 "algorithms_used": ["face_recognition", "dlib", "easyocr", "opencv"]
#             }
#         }
        
#         logger.info(f"Verification completed - ID: {verification_result['verification_id']}, Passed: {overall_passed}")
#         return verification_result
        
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Complete verification error: {e}")
#         raise HTTPException(status_code=500, detail=f"Verification failed: {str(e)}")
    
#     finally:
#         # Cleanup all temporary files
#         for temp_file in temp_files:
#             try:
#                 if os.path.exists(temp_file):
#                     os.remove(temp_file)
#             except Exception as e:
#                 logger.warning(f"Could not remove temp file {temp_file}: {e}")

# @app.post("/liveness-detection", response_model=Dict[str, Any])
# async def liveness_detection_only(
#     video_file: UploadFile = File(..., description="Video file for liveness detection")
# ):
#     """
#     Standalone liveness detection endpoint
#     """
#     temp_files = []
    
#     try:
#         if not video_file.content_type.startswith('video/'):
#             raise HTTPException(status_code=400, detail="Invalid video file format")
        
#         video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
#         temp_files.append(video_path)
        
#         await save_upload_file(video_file, video_path)
        
#         # Extract frames
#         frames, error = video_processor.extract_frames_from_video(video_path)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Video processing failed: {error}")
        
#         # Perform liveness detection
#         liveness_result, error = video_processor.detect_liveness(frames)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Liveness detection failed: {error}")
        
#         result = {
#             "verification_id": str(uuid.uuid4()),
#             "timestamp": datetime.now().isoformat(),
#             "liveness_result": liveness_result,
#             "video_info": {
#                 "frames_processed": len(frames),
#                 "file_size_mb": round(len(await video_file.read()) / (1024 * 1024), 2)
#             }
#         }
        
#         return result
        
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Liveness detection error: {e}")
#         raise HTTPException(status_code=500, detail=f"Liveness detection failed: {str(e)}")
    
#     finally:
#         for temp_file in temp_files:
#             try:
#                 if os.path.exists(temp_file):
#                     os.remove(temp_file)
#             except Exception as e:
#                 logger.warning(f"Could not remove temp file {temp_file}: {e}")

# # Helper methods for main.py
# def _calculate_document_similarity(text_sim: float, numbers_match: bool, type_match: bool, 
#                                  ocr1_results: List, ocr2_results: List) -> float:
#     """Calculate overall document similarity score"""
#     # Base similarity from text
#     similarity = text_sim * 0.4
    
#     # Number matching bonus
#     if numbers_match:
#         similarity += 0.3
    
#     # Document type matching bonus
#     if type_match:
#         similarity += 0.2
    
#     # OCR confidence bonus
#     if ocr1_results and ocr2_results:
#         avg_conf1 = sum([r[2] for r in ocr1_results]) / len(ocr1_results)
#         avg_conf2 = sum([r[2] for r in ocr2_results]) / len(ocr2_results)
#         conf_bonus = min(avg_conf1, avg_conf2) * 0.1
#         similarity += conf_bonus
    
#     return min(1.0, similarity)

# def _get_similarity_confidence_level(similarity: float) -> str:
#     """Get confidence level for document similarity"""
#     if similarity >= 0.8:
#         return "Very High"
#     elif similarity >= 0.6:
#         return "High"
#     elif similarity >= 0.4:
#         return "Medium"
#     elif similarity >= 0.2:
#         return "Low"
#     else:
#         return "Very Low"

# def _get_risk_level(risk_score: float) -> str:
#     """Convert risk score to risk level"""
#     if risk_score <= 20:
#         return "Low Risk"
#     elif risk_score <= 40:
#         return "Medium Risk"
#     elif risk_score <= 60:
#         return "High Risk"
#     else:
#         return "Very High Risk"

# def _generate_verification_summary(passed: bool, risk_score: float, liveness: Dict, face_match: Dict) -> str:
#     """Generate human-readable verification summary"""
#     if passed and risk_score <= 30:
#         return "Verification successful - High confidence in user identity"
#     elif passed and risk_score <= 50:
#         return "Verification passed - Medium confidence, some minor concerns"
#     elif not passed and risk_score <= 60:
#         return "Verification failed - Manual review recommended"
#     else:
#         return "Verification failed - High risk of fraud detected"

# @app.get("/health")
# async def health_check():
#     """Health check endpoint with system status"""
#     try:
#         # Test core components
#         test_image = np.zeros((100, 100, 3), dtype=np.uint8)
        
#         # Test face detection
#         face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
#         faces = face_cascade.detectMultiScale(test_image)
        
#         # Test OCR
#         ocr_test = doc_processor.ocr_reader.readtext(test_image)
        
#         return {
#             "status": "healthy",
#             "timestamp": datetime.now().isoformat(),
#             "components": {
#                 "face_detection": "operational",
#                 "ocr_engine": "operational",
#                 "liveness_detector": "operational" if video_processor.liveness_detector.predictor else "limited",
#                 "face_matching": "operational"
#             },
#             "version": "2.0.0"
#         }
#     except Exception as e:
#         logger.error(f"Health check failed: {e}")
#         return {
#             "status": "degraded",
#             "timestamp": datetime.now().isoformat(),
#             "error": str(e)
#         }

# @app.get("/")
# async def root():
#     """Root endpoint with API information"""
#     return {
#         "message": "eKYC Fraud Detection API",
#         "version": "2.0.0",
#         "endpoints": {
#             "complete_verification": "POST /complete-verification - Full eKYC pipeline",
#             "face_matching": "POST /verify-face-match - Face matching only",
#             "document_comparison": "POST /verify-document-match - Document comparison only",
#             "liveness_detection": "POST /liveness-detection - Liveness detection only",
#             "health": "GET /health - System health check"
#         },
#         "features": [
#             "Advanced liveness detection",
#             "High-accuracy face matching",
#             "Multi-document support",
#             "OCR with preprocessing",
#             "Risk scoring and recommendations"
#         ]
#     }

# if __name__ == "__main__":
#     import uvicorn
    
#     # Ensure temp directory exists
#     os.makedirs(tempfile.gettempdir(), exist_ok=True)
    
#     logger.info("Starting eKYC FastAPI server...")
#     uvicorn.run(
#         app, 
#         host="0.0.0.0", 
#         port=8000,
#         reload=True,  # Remove in production
#         log_level="info"
#     )


# from fastapi import FastAPI, File, UploadFile, HTTPException, Form, BackgroundTasks
# from fastapi.responses import JSONResponse
# from fastapi.middleware.cors import CORSMiddleware
# import cv2
# import numpy as np
# import logging
# from typing import List, Dict, Any, Optional
# import base64
# import io
# from PIL import Image
# import asyncio
# import aiofiles
# import hashlib
# from datetime import datetime
# import json
# import uuid
# from pathlib import Path
# import os
# import tempfile
# from pydantic import BaseModel

# # Import our custom modules
# from app.face_doc_matcher import FaceMatchingService, DocumentProcessor, VideoProcessor, LivenessDetector

# # Configure logging
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)

# # Initialize FastAPI app
# # app = FastAPI(
# #     title="eKYC Fraud Detection API",
# #     version="2.0.0",
# #     description="Industry-level eKYC system with face matching, liveness detection, and document verification"
# # )

# # Add CORS middleware
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],  # Configure this for production
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# # Initialize services
# face_matcher = FaceMatchingService(tolerance=0.4)
# doc_processor = DocumentProcessor()
# video_processor = VideoProcessor()

# # Pydantic models for responses
# class LivenessResult(BaseModel):
#     is_live: bool
#     confidence: float
#     confidence_level: str
#     blink_count: int
#     movement_score: float
#     checks_passed: int
#     total_checks: int

# class FaceMatchResult(BaseModel):
#     match: bool
#     similarity: float
#     confidence: str
#     confidence_score: float
#     video_face_detected: bool
#     document_face_detected: bool

# class DocumentAnalysis(BaseModel):
#     document_type: str
#     extracted_text: str
#     document_numbers: List[str]
#     face_extracted: bool
#     ocr_confidence: float

# class VerificationResponse(BaseModel):
#     verification_id: str
#     timestamp: str
#     liveness_detection: Dict[str, Any]
#     face_matching: Dict[str, Any]
#     document_analysis: Dict[str, Any]
#     document_comparison: Optional[Dict[str, Any]]
#     overall_verification: Dict[str, Any]

# # Utility functions
# async def save_upload_file(upload_file: UploadFile, destination: str) -> None:
#     """Save uploaded file to destination"""
#     try:
#         async with aiofiles.open(destination, 'wb') as f:
#             content = await upload_file.read()
#             await f.write(content)
#     except Exception as e:
#         logger.error(f"Error saving file {destination}: {e}")
#         raise HTTPException(status_code=500, detail=f"Error saving file: {str(e)}")

# def calculate_text_similarity(text1: str, text2: str) -> float:
#     """Calculate similarity between two text strings"""
#     words1 = set(text1.lower().split())
#     words2 = set(text2.lower().split())
    
#     if not words1 and not words2:
#         return 1.0
#     if not words1 or not words2:
#         return 0.0
        
#     intersection = words1.intersection(words2)
#     union = words1.union(words2)
    
#     return len(intersection) / len(union)

# def calculate_overall_verification(liveness_result: Dict, face_match_result: Dict, ref_doc_match: Optional[Dict]) -> bool:
#     """Calculate overall verification status"""
#     checks_passed = 0
#     total_checks = 0
    
#     # Liveness check (weight: 2)
#     total_checks += 2
#     if liveness_result and liveness_result.get('is_live', False):
#         if liveness_result.get('confidence', 0) >= 70:
#             checks_passed += 2
#         elif liveness_result.get('confidence', 0) >= 50:
#             checks_passed += 1
    
#     # Face matching check (weight: 3)
#     total_checks += 3
#     if face_match_result and face_match_result.get('match', False):
#         similarity = face_match_result.get('similarity', 0)
#         if similarity >= 0.8:
#             checks_passed += 3
#         elif similarity >= 0.7:
#             checks_passed += 2
#         elif similarity >= 0.6:
#             checks_passed += 1
    
#     # Document comparison check (weight: 1)
#     if ref_doc_match:
#         total_checks += 1
#         if ref_doc_match.get('numbers_match', False) and ref_doc_match.get('text_similarity', 0) > 0.5:
#             checks_passed += 1
    
#     # Need at least 70% of weighted checks to pass
#     return checks_passed >= (total_checks * 0.7)

# def calculate_risk_score(liveness_result: Dict, face_match_result: Dict, ref_doc_match: Optional[Dict]) -> float:
#     """Calculate risk score (0-100, lower is better)"""
#     risk_score = 0.0
    
#     # Liveness risk (max 40 points)
#     if not liveness_result or not liveness_result.get('is_live', False):
#         risk_score += 40
#     else:
#         confidence = liveness_result.get('confidence', 0)
#         risk_score += max(0, 30 - (confidence * 0.3))
    
#     # Face matching risk (max 45 points)
#     if not face_match_result or not face_match_result.get('match', False):
#         risk_score += 45
#     else:
#         similarity = face_match_result.get('similarity', 0)
#         risk_score += max(0, 35 - (similarity * 35))
    
#     # Document comparison risk (max 15 points)
#     if ref_doc_match:
#         if not ref_doc_match.get('numbers_match', False):
#             risk_score += 10
#         if ref_doc_match.get('text_similarity', 0) < 0.5:
#             risk_score += 5
    
#     return min(100.0, max(0.0, risk_score))

# def generate_recommendations(liveness_result: Dict, face_match_result: Dict, ref_doc_match: Optional[Dict]) -> List[str]:
#     """Generate actionable recommendations based on verification results"""
#     recommendations = []
    
#     # Liveness recommendations
#     if not liveness_result or not liveness_result.get('is_live', False):
#         if liveness_result:
#             if liveness_result.get('blink_count', 0) < 2:
#                 recommendations.append("Insufficient blinks detected - ask user to blink naturally during recording")
#             if liveness_result.get('movement_score', 0) < 20:
#                 recommendations.append("Limited face movement - request slight head movements during verification")
#             if liveness_result.get('average_quality', 0) < 100:
#                 recommendations.append("Poor video quality - ensure good lighting and stable camera")
#         else:
#             recommendations.append("Liveness detection failed - request new video with clear face visibility")
    
#     # Face matching recommendations
#     if not face_match_result or face_match_result.get('similarity', 0) < 0.7:
#         recommendations.append("Low face similarity - verify document photo clarity and user identity")
#         if face_match_result and face_match_result.get('similarity', 0) < 0.5:
#             recommendations.append("Very low face match - manual review required")
    
#     # Document recommendations
#     if ref_doc_match:
#         if not ref_doc_match.get('numbers_match', False):
#             recommendations.append("Document numbers don't match - verify document authenticity")
#         if ref_doc_match.get('text_similarity', 0) < 0.3:
#             recommendations.append("Significant text differences between documents - manual verification needed")
    
#     if not recommendations:
#         recommendations.append("All verification checks passed successfully")
    
#     return recommendations

# # API Endpoints

# @app.post("/verify-face-match", response_model=Dict[str, Any])
# async def verify_face_match(
#     video_file: UploadFile = File(..., description="Video file for face extraction"),
#     document_file: UploadFile = File(..., description="Identity document with photo")
# ):
#     """
#     Face matching between video and document photo
#     """
#     temp_files = []
    
#     try:
#         # Validate file types
#         if not video_file.content_type.startswith('video/'):
#             raise HTTPException(status_code=400, detail="Invalid video file format")
        
#         if not document_file.content_type.startswith('image/'):
#             raise HTTPException(status_code=400, detail="Invalid document image format")
        
#         # Create temporary files
#         video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
#         doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
#         temp_files.extend([video_path, doc_path])
        
#         # Save files
#         await save_upload_file(video_file, video_path)
#         await save_upload_file(document_file, doc_path)
        
#         # Process video
#         frames, error = video_processor.extract_frames_from_video(video_path)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Video processing failed: {error}")
        
#         # Get best frame
#         best_frame, frame_index = video_processor.get_best_frame(frames)
#         if best_frame is None:
#             raise HTTPException(status_code=400, detail="No suitable face found in video")
        
#         # Extract face encoding from video
#         video_encoding, error = face_matcher.extract_face_encodings(best_frame)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Video face extraction failed: {error}")
        
#         # Process document
#         doc_image = cv2.imread(doc_path)
#         if doc_image is None:
#             raise HTTPException(status_code=400, detail="Could not read document image")
        
#         # Extract face from document
#         doc_face, error = doc_processor.extract_face_from_document(doc_image)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Document face extraction failed: {error}")
        
#         # Extract face encoding from document
#         doc_encoding, error = face_matcher.extract_face_encodings(doc_face)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Document face encoding failed: {error}")
        
#         # Compare faces
#         match_result = face_matcher.compare_faces(video_encoding, doc_encoding)
        
#         result = {
#             "verification_id": str(uuid.uuid4()),
#             "timestamp": datetime.now().isoformat(),
#             "face_matching": {
#                 "match": match_result["match"],
#                 "similarity": match_result["similarity"],
#                 "cosine_similarity": match_result["cosine_similarity"],
#                 "distance": match_result["distance"],
#                 "confidence": match_result["confidence"],
#                 "confidence_score": match_result["confidence_score"],
#                 "video_face_detected": True,
#                 "document_face_detected": True,
#                 "selected_frame_index": frame_index
#             },
#             "processing_info": {
#                 "total_frames_processed": len(frames),
#                 "video_duration_estimate": len(frames) / 30,  # Assuming 30fps
#                 "document_processed": True
#             }
#         }
        
#         return result
        
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Face matching verification error: {e}")
#         raise HTTPException(status_code=500, detail=f"Face matching failed: {str(e)}")
    
#     finally:
#         # Cleanup temporary files
#         for temp_file in temp_files:
#             try:
#                 if os.path.exists(temp_file):
#                     os.remove(temp_file)
#             except Exception as e:
#                 logger.warning(f"Could not remove temp file {temp_file}: {e}")

# @app.post("/verify-document-match", response_model=Dict[str, Any])
# async def verify_document_match(
#     video_document: UploadFile = File(..., description="Document shown in video"),
#     reference_document: UploadFile = File(..., description="Reference document file")
# ):
#     """
#     Compare documents shown in video vs reference document
#     """
#     temp_files = []
    
#     try:
#         # Validate file types
#         if not video_document.content_type.startswith('image/'):
#             raise HTTPException(status_code=400, detail="Invalid video document format")
        
#         if not reference_document.content_type.startswith('image/'):
#             raise HTTPException(status_code=400, detail="Invalid reference document format")
        
#         # Create temporary files
#         video_doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
#         ref_doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
#         temp_files.extend([video_doc_path, ref_doc_path])
        
#         # Save files
#         await save_upload_file(video_document, video_doc_path)
#         await save_upload_file(reference_document, ref_doc_path)
        
#         # Process video document
#         video_doc_image = cv2.imread(video_doc_path)
#         video_doc_text, video_ocr_results = doc_processor.extract_text_from_image(video_doc_image)
#         video_doc_type = doc_processor.identify_document_type(video_doc_text)
#         video_doc_numbers = doc_processor.validate_document_number(video_doc_text, video_doc_type)
        
#         # Process reference document
#         ref_doc_image = cv2.imread(ref_doc_path)
#         ref_doc_text, ref_ocr_results = doc_processor.extract_text_from_image(ref_doc_image)
#         ref_doc_type = doc_processor.identify_document_type(ref_doc_text)
#         ref_doc_numbers = doc_processor.validate_document_number(ref_doc_text, ref_doc_type)
        
#         # Compare documents
#         text_similarity = calculate_text_similarity(video_doc_text, ref_doc_text)
#         numbers_match = bool(set(video_doc_numbers) & set(ref_doc_numbers)) if video_doc_numbers and ref_doc_numbers else False
#         type_match = video_doc_type == ref_doc_type and video_doc_type != 'unknown'
        
#         # Calculate overall document similarity
#         overall_similarity = self._calculate_document_similarity(
#             text_similarity, numbers_match, type_match, video_ocr_results, ref_ocr_results
#         )
        
#         result = {
#             "verification_id": str(uuid.uuid4()),
#             "timestamp": datetime.now().isoformat(),
#             "video_document": {
#                 "document_type": video_doc_type,
#                 "extracted_text": video_doc_text[:500],
#                 "document_numbers": video_doc_numbers,
#                 "ocr_confidence": sum([r[2] for r in video_ocr_results]) / len(video_ocr_results) if video_ocr_results else 0
#             },
#             "reference_document": {
#                 "document_type": ref_doc_type,
#                 "extracted_text": ref_doc_text[:500],
#                 "document_numbers": ref_doc_numbers,
#                 "ocr_confidence": sum([r[2] for r in ref_ocr_results]) / len(ref_ocr_results) if ref_ocr_results else 0
#             },
#             "comparison_result": {
#                 "documents_match": overall_similarity > 0.7,
#                 "text_similarity": text_similarity,
#                 "numbers_match": numbers_match,
#                 "document_types_match": type_match,
#                 "overall_similarity": overall_similarity,
#                 "matching_numbers": list(set(video_doc_numbers) & set(ref_doc_numbers)),
#                 "confidence_level": self._get_similarity_confidence_level(overall_similarity)
#             }
#         }
        
#         return result
        
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Document matching error: {e}")
#         raise HTTPException(status_code=500, detail=f"Document matching failed: {str(e)}")
    
#     finally:
#         # Cleanup temporary files
#         for temp_file in temp_files:
#             try:
#                 if os.path.exists(temp_file):
#                     os.remove(temp_file)
#             except Exception as e:
#                 logger.warning(f"Could not remove temp file {temp_file}: {e}")

# @app.post("/complete-verification", response_model=Dict[str, Any])
# async def complete_verification(
#     video_file: UploadFile = File(..., description="Video file for liveness and face verification"),
#     document_file: UploadFile = File(..., description="Identity document with photo"),
#     reference_document: Optional[UploadFile] = File(None, description="Optional reference document for comparison")
# ):
#     """
#     Complete eKYC verification pipeline
#     - Video liveness detection
#     - Face matching between video and document
#     - Document analysis and validation
#     - Optional document comparison
#     """
#     temp_files = []
    
#     try:
#         # Validate file types
#         if not video_file.content_type.startswith('video/'):
#             raise HTTPException(status_code=400, detail="Invalid video file format")
        
#         if not document_file.content_type.startswith('image/'):
#             raise HTTPException(status_code=400, detail="Invalid document image format")
        
#         # Create temporary files
#         video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
#         doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
#         temp_files.extend([video_path, doc_path])
        
#         # Save uploaded files
#         await save_upload_file(video_file, video_path)
#         await save_upload_file(document_file, doc_path)
        
#         logger.info(f"Processing verification for files: {video_file.filename}, {document_file.filename}")
        
#         # Step 1: Process video for liveness and face extraction
#         frames, error = video_processor.extract_frames_from_video(video_path)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Video processing failed: {error}")
        
#         # Perform liveness detection
#         liveness_result, error = video_processor.detect_liveness(frames)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Liveness detection failed: {error}")
        
#         # Get best frame for face matching
#         best_frame, frame_index = video_processor.get_best_frame(frames)
#         if best_frame is None:
#             raise HTTPException(status_code=400, detail="No suitable frame found in video")
        
#         # Extract face encoding from video
#         video_encoding, error = face_matcher.extract_face_encodings(best_frame)
#         video_face_detected = video_encoding is not None
        
#         # Step 2: Process document
#         doc_image = cv2.imread(doc_path)
#         if doc_image is None:
#             raise HTTPException(status_code=400, detail="Could not read document image")
        
#         # Extract text from document
#         doc_text, ocr_results = doc_processor.extract_text_from_image(doc_image)
#         doc_type = doc_processor.identify_document_type(doc_text)
#         doc_numbers = doc_processor.validate_document_number(doc_text, doc_type)
        
#         # Extract face from document
#         doc_face, error = doc_processor.extract_face_from_document(doc_image)
#         doc_encoding = None
#         doc_face_detected = False
        
#         if doc_face is not None:
#             doc_encoding, error = face_matcher.extract_face_encodings(doc_face)
#             doc_face_detected = doc_encoding is not None
        
#         # Step 3: Compare faces
#         face_match_result = None
#         if video_face_detected and doc_face_detected:
#             face_match_result = face_matcher.compare_faces(video_encoding, doc_encoding)
#         else:
#             face_match_result = {
#                 "match": False,
#                 "similarity": 0.0,
#                 "cosine_similarity": 0.0,
#                 "distance": 1.0,
#                 "confidence": "N/A",
#                 "confidence_score": 0.0
#             }
        
#         # Step 4: Process reference document (if provided)
#         ref_doc_match = None
#         if reference_document:
#             if not reference_document.content_type.startswith('image/'):
#                 raise HTTPException(status_code=400, detail="Invalid reference document format")
            
#             ref_doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
#             temp_files.append(ref_doc_path)
            
#             await save_upload_file(reference_document, ref_doc_path)
            
#             ref_doc_image = cv2.imread(ref_doc_path)
#             ref_doc_text, ref_ocr_results = doc_processor.extract_text_from_image(ref_doc_image)
#             ref_doc_type = doc_processor.identify_document_type(ref_doc_text)
#             ref_doc_numbers = doc_processor.validate_document_number(ref_doc_text, ref_doc_type)
            
#             # Compare documents
#             text_similarity = calculate_text_similarity(doc_text, ref_doc_text)
#             numbers_match = bool(set(doc_numbers) & set(ref_doc_numbers)) if doc_numbers and ref_doc_numbers else False
            
#             ref_doc_match = {
#                 "text_similarity": text_similarity,
#                 "numbers_match": numbers_match,
#                 "document_types_match": doc_type == ref_doc_type,
#                 "extracted_numbers_video": doc_numbers,
#                 "extracted_numbers_reference": ref_doc_numbers,
#                 "matching_numbers": list(set(doc_numbers) & set(ref_doc_numbers)),
#                 "overall_similarity": self._calculate_document_similarity(
#                     text_similarity, numbers_match, doc_type == ref_doc_type, ocr_results, ref_ocr_results
#                 )
#             }
        
#         # Step 5: Calculate overall verification results
#         overall_passed = calculate_overall_verification(liveness_result, face_match_result, ref_doc_match)
#         risk_score = calculate_risk_score(liveness_result, face_match_result, ref_doc_match)
#         recommendations = generate_recommendations(liveness_result, face_match_result, ref_doc_match)
        
#         # Compile final result
#         verification_result = {
#             "verification_id": str(uuid.uuid4()),
#             "timestamp": datetime.now().isoformat(),
#             "status": "completed",
#             "liveness_detection": liveness_result,
#             "face_matching": {
#                 "video_face_detected": video_face_detected,
#                 "document_face_detected": doc_face_detected,
#                 "faces_match": face_match_result["match"],
#                 "similarity_score": face_match_result["similarity"],
#                 "cosine_similarity": face_match_result["cosine_similarity"],
#                 "confidence": face_match_result["confidence"],
#                 "confidence_score": face_match_result["confidence_score"],
#                 "selected_frame_index": frame_index
#             },
#             "document_analysis": {
#                 "document_type": doc_type,
#                 "extracted_text": doc_text[:500],  # Limit for response size
#                 "document_numbers": doc_numbers,
#                 "face_extracted_from_document": doc_face_detected,
#                 "ocr_confidence": sum([result[2] for result in ocr_results]) / len(ocr_results) if ocr_results else 0,
#                 "text_regions_found": len(ocr_results)
#             },
#             "document_comparison": ref_doc_match,
#             "overall_verification": {
#                 "verification_passed": overall_passed,
#                 "risk_score": risk_score,
#                 "risk_level": self._get_risk_level(risk_score),
#                 "recommendations": recommendations,
#                 "summary": self._generate_verification_summary(overall_passed, risk_score, liveness_result, face_match_result)
#             },
#             "processing_metadata": {
#                 "total_frames_analyzed": len(frames),
#                 "processing_time_estimate": "< 30 seconds",
#                 "algorithms_used": ["face_recognition", "dlib", "easyocr", "opencv"]
#             }
#         }
        
#         logger.info(f"Verification completed - ID: {verification_result['verification_id']}, Passed: {overall_passed}")
#         return verification_result
        
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Complete verification error: {e}")
#         raise HTTPException(status_code=500, detail=f"Verification failed: {str(e)}")
    
#     finally:
#         # Cleanup all temporary files
#         for temp_file in temp_files:
#             try:
#                 if os.path.exists(temp_file):
#                     os.remove(temp_file)
#             except Exception as e:
#                 logger.warning(f"Could not remove temp file {temp_file}: {e}")

# @app.post("/liveness-detection", response_model=Dict[str, Any])
# async def liveness_detection_only(
#     video_file: UploadFile = File(..., description="Video file for liveness detection")
# ):
#     """
#     Standalone liveness detection endpoint
#     """
#     temp_files = []
    
#     try:
#         if not video_file.content_type.startswith('video/'):
#             raise HTTPException(status_code=400, detail="Invalid video file format")
        
#         video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
#         temp_files.append(video_path)
        
#         await save_upload_file(video_file, video_path)
        
#         # Extract frames
#         frames, error = video_processor.extract_frames_from_video(video_path)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Video processing failed: {error}")
        
#         # Perform liveness detection
#         liveness_result, error = video_processor.detect_liveness(frames)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Liveness detection failed: {error}")
        
#         result = {
#             "verification_id": str(uuid.uuid4()),
#             "timestamp": datetime.now().isoformat(),
#             "liveness_result": liveness_result,
#             "video_info": {
#                 "frames_processed": len(frames),
#                 "file_size_mb": round(len(await video_file.read()) / (1024 * 1024), 2)
#             }
#         }
        
#         return result
        
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Liveness detection error: {e}")
#         raise HTTPException(status_code=500, detail=f"Liveness detection failed: {str(e)}")
    
#     finally:
#         for temp_file in temp_files:
#             try:
#                 if os.path.exists(temp_file):
#                     os.remove(temp_file)
#             except Exception as e:
#                 logger.warning(f"Could not remove temp file {temp_file}: {e}")

# # Helper methods for main.py
# def _calculate_document_similarity(text_sim: float, numbers_match: bool, type_match: bool, 
#                                  ocr1_results: List, ocr2_results: List) -> float:
#     """Calculate overall document similarity score"""
#     # Base similarity from text
#     similarity = text_sim * 0.4
    
#     # Number matching bonus
#     if numbers_match:
#         similarity += 0.3
    
#     # Document type matching bonus
#     if type_match:
#         similarity += 0.2
    
#     # OCR confidence bonus
#     if ocr1_results and ocr2_results:
#         avg_conf1 = sum([r[2] for r in ocr1_results]) / len(ocr1_results)
#         avg_conf2 = sum([r[2] for r in ocr2_results]) / len(ocr2_results)
#         conf_bonus = min(avg_conf1, avg_conf2) * 0.1
#         similarity += conf_bonus
    
#     return min(1.0, similarity)

# def _get_similarity_confidence_level(similarity: float) -> str:
#     """Get confidence level for document similarity"""
#     if similarity >= 0.8:
#         return "Very High"
#     elif similarity >= 0.6:
#         return "High"
#     elif similarity >= 0.4:
#         return "Medium"
#     elif similarity >= 0.2:
#         return "Low"
#     else:
#         return "Very Low"

# def _get_risk_level(risk_score: float) -> str:
#     """Convert risk score to risk level"""
#     if risk_score <= 20:
#         return "Low Risk"
#     elif risk_score <= 40:
#         return "Medium Risk"
#     elif risk_score <= 60:
#         return "High Risk"
#     else:
#         return "Very High Risk"

# def _generate_verification_summary(passed: bool, risk_score: float, liveness: Dict, face_match: Dict) -> str:
#     """Generate human-readable verification summary"""
#     if passed and risk_score <= 30:
#         return "Verification successful - High confidence in user identity"
#     elif passed and risk_score <= 50:
#         return "Verification passed - Medium confidence, some minor concerns"
#     elif not passed and risk_score <= 60:
#         return "Verification failed - Manual review recommended"
#     else:
#         return "Verification failed - High risk of fraud detected"

# @app.post("/debug-video-analysis", response_model=Dict[str, Any])
# async def debug_video_analysis(
#     video_file: UploadFile = File(..., description="Video file for debugging")
# ):
#     """
#     Debug endpoint to analyze video processing step by step
#     """
#     temp_files = []
    
#     try:
#         if not video_file.content_type.startswith('video/'):
#             raise HTTPException(status_code=400, detail="Invalid video file format")
        
#         video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
#         temp_files.append(video_path)
        
#         await save_upload_file(video_file, video_path)
        
#         # Extract frames with detailed analysis
#         cap = cv2.VideoCapture(video_path)
#         total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
#         fps = cap.get(cv2.CAP_PROP_FPS)
        
#         frame_analysis = []
#         frame_count = 0
        
#         # Analyze first 10 frames in detail
#         while frame_count < min(10, total_frames):
#             ret, frame = cap.read()
#             if not ret:
#                 break
            
#             gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
#             # Try different face detection parameters
#             detection_results = {}
            
#             params_to_test = [
#                 {'name': 'strict', 'scaleFactor': 1.3, 'minNeighbors': 5, 'minSize': (50, 50)},
#                 {'name': 'medium', 'scaleFactor': 1.1, 'minNeighbors': 3, 'minSize': (30, 30)},
#                 {'name': 'lenient', 'scaleFactor': 1.05, 'minNeighbors': 2, 'minSize': (20, 20)},
#             ]
            
#             for params in params_to_test:
#                 faces = video_processor.face_cascade.detectMultiScale(
#                     gray,
#                     scaleFactor=params['scaleFactor'],
#                     minNeighbors=params['minNeighbors'],
#                     minSize=params['minSize']
#                 )
#                 detection_results[params['name']] = {
#                     'faces_found': len(faces),
#                     'face_sizes': [{'width': w, 'height': h, 'area': w*h} for x, y, w, h in faces]
#                 }
            
#             # Quality metrics
#             blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()
#             brightness = np.mean(gray)
            
#             frame_analysis.append({
#                 'frame_number': frame_count,
#                 'blur_score': float(blur_score),
#                 'brightness': float(brightness),
#                 'detection_results': detection_results,
#                 'frame_shape': frame.shape
#             })
            
#             frame_count += 1
        
#         cap.release()
        
#         # Now test our standard processing
#         frames, error = video_processor.extract_frames_from_video(video_path)
#         processing_result = {}
        
#         if frames:
#             best_frame, best_index = video_processor.get_best_frame(frames)
            
#             processing_result = {
#                 'frames_extracted': len(frames),
#                 'best_frame_index': best_index,
#                 'best_frame_found': best_frame is not None
#             }
            
#             if best_frame is not None:
#                 # Try face encoding on best frame
#                 try:
#                     encoding, encoding_error = face_matcher.extract_face_encodings(best_frame)
#                     processing_result['face_encoding_success'] = encoding is not None
#                     processing_result['encoding_error'] = encoding_error
#                 except Exception as e:
#                     processing_result['face_encoding_success'] = False
#                     processing_result['encoding_error'] = str(e)
#         else:
#             processing_result = {
#                 'frames_extracted': 0,
#                 'extraction_error': error
#             }
        
#         result = {
#             "debug_id": str(uuid.uuid4()),
#             "timestamp": datetime.now().isoformat(),
#             "video_info": {
#                 "total_frames": total_frames,
#                 "fps": float(fps) if fps else 0,
#                 "filename": video_file.filename,
#                 "content_type": video_file.content_type
#             },
#             "frame_by_frame_analysis": frame_analysis,
#             "processing_pipeline_result": processing_result,
#             "recommendations": self._generate_debug_recommendations(frame_analysis, processing_result)
#         }
        
#         return result
        
#     except Exception as e:
#         logger.error(f"Debug analysis error: {e}")
#         raise HTTPException(status_code=500, detail=f"Debug analysis failed: {str(e)}")
    
#     finally:
#         for temp_file in temp_files:
#             try:
#                 if os.path.exists(temp_file):
#                     os.remove(temp_file)
#             except Exception as e:
#                 logger.warning(f"Could not remove temp file {temp_file}: {e}")

# def _generate_debug_recommendations(frame_analysis: List, processing_result: Dict) -> List[str]:
#     """Generate debugging recommendations"""
#     recommendations = []
    
#     if not frame_analysis:
#         recommendations.append("No frames could be analyzed - check if video file is valid")
#         return recommendations
    
#     # Check detection rates
#     detection_rates = {}
#     for frame in frame_analysis:
#         for method, result in frame['detection_results'].items():
#             if method not in detection_rates:
#                 detection_rates[method] = []
#             detection_rates[method].append(result['faces_found'] > 0)
    
#     for method, results in detection_rates.items():
#         success_rate = sum(results) / len(results)
#         if success_rate == 0:
#             recommendations.append(f"No faces detected with {method} parameters")
#         elif success_rate < 0.5:
#             recommendations.append(f"Low face detection rate ({success_rate:.1%}) with {method} parameters")
    
#     # Check quality issues
#     avg_blur = np.mean([f['blur_score'] for f in frame_analysis])
#     avg_brightness = np.mean([f['brightness'] for f in frame_analysis])
    
#     if avg_blur < 50:
#         recommendations.append(f"Video appears blurry (avg blur score: {avg_blur:.1f}) - try better lighting or stable recording")
    
#     if avg_brightness < 50:
#         recommendations.append(f"Video is too dark (avg brightness: {avg_brightness:.1f}) - increase lighting")
#     elif avg_brightness > 200:
#         recommendations.append(f"Video is overexposed (avg brightness: {avg_brightness:.1f}) - reduce lighting")
    
#     # Check processing results
#     if processing_result.get('frames_extracted', 0) == 0:
#         recommendations.append("No frames passed quality checks - consider lowering quality thresholds")
    
#     if not processing_result.get('best_frame_found', False):
#         recommendations.append("No best frame could be selected - try recording with face more centered")
    
#     if not processing_result.get('face_encoding_success', False):
#         recommendations.append("Face encoding failed - ensure clear, front-facing face in video")
    
#     if not recommendations:
#         recommendations.append("Video analysis completed successfully - no issues detected")
    
#     return recommendations
#     """Health check endpoint with system status"""
#     try:
#         # Test core components
#         test_image = np.zeros((100, 100, 3), dtype=np.uint8)
        
#         # Test face detection
#         face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
#         faces = face_cascade.detectMultiScale(test_image)
        
#         # Test OCR
#         ocr_test = doc_processor.ocr_reader.readtext(test_image)
        
#         return {
#             "status": "healthy",
#             "timestamp": datetime.now().isoformat(),
#             "components": {
#                 "face_detection": "operational",
#                 "ocr_engine": "operational",
#                 "liveness_detector": "operational" if video_processor.liveness_detector.predictor else "limited",
#                 "face_matching": "operational"
#             },
#             "version": "2.0.0"
#         }
#     except Exception as e:
#         logger.error(f"Health check failed: {e}")
#         return {
#             "status": "degraded",
#             "timestamp": datetime.now().isoformat(),
#             "error": str(e)
#         }

# @app.get("/")
# async def root():
#     """Root endpoint with API information"""
#     return {
#         "message": "eKYC Fraud Detection API",
#         "version": "2.0.0",
#         "endpoints": {
#             "complete_verification": "POST /complete-verification - Full eKYC pipeline",
#             "face_matching": "POST /verify-face-match - Face matching only",
#             "document_comparison": "POST /verify-document-match - Document comparison only",
#             "liveness_detection": "POST /liveness-detection - Liveness detection only",
#             "health": "GET /health - System health check"
#         },
#         "features": [
#             "Advanced liveness detection",
#             "High-accuracy face matching",
#             "Multi-document support",
#             "OCR with preprocessing",
#             "Risk scoring and recommendations"
#         ]
#     }

# if __name__ == "__main__":
#     import uvicorn
    
#     # Ensure temp directory exists
#     os.makedirs(tempfile.gettempdir(), exist_ok=True)
    
#     logger.info("Starting eKYC FastAPI server...")
#     uvicorn.run(
#         app, 
#         host="0.0.0.0", 
#         port=8000,
#         reload=True,  # Remove in production
#         log_level="info"
#     )

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
import cv2
import numpy as np
import logging
from typing import List, Dict, Any, Optional
import uuid
from datetime import datetime
import asyncio
import aiofiles
import tempfile
from pydantic import BaseModel
import os

# Import our custom modules
from app.face_doc_matcher import FaceMatchingService, DocumentProcessor, VideoProcessor, LivenessDetector

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
# app = FastAPI(
#     title="eKYC Fraud Detection API",
#     version="2.0.0",
#     description="Industry-level eKYC system with face matching, liveness detection, and document verification"
# )

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
# face_matcher = FaceMatchingService(tolerance=0.4)
face_matcher = FaceMatchingService(target_fmr=0.02) 
doc_processor = DocumentProcessor()
video_processor = VideoProcessor()

# Pydantic models for responses (kept for docs; we still JSON-encode explicitly)
class LivenessResult(BaseModel):
    is_live: bool
    confidence: float
    confidence_level: str
    blink_count: int
    movement_score: float
    checks_passed: int
    total_checks: int

class FaceMatchResult(BaseModel):
    match: bool
    similarity: float
    confidence: str
    confidence_score: float
    video_face_detected: bool
    document_face_detected: bool

class DocumentAnalysis(BaseModel):
    document_type: str
    extracted_text: str
    document_numbers: List[str]
    face_extracted: bool
    ocr_confidence: float

class VerificationResponse(BaseModel):
    verification_id: str
    timestamp: str
    liveness_detection: Dict[str, Any]
    face_matching: Dict[str, Any]
    document_analysis: Dict[str, Any]
    document_comparison: Optional[Dict[str, Any]]
    overall_verification: Dict[str, Any]

# ---------------------------
# Utility functions
# ---------------------------

async def save_upload_file(upload_file: UploadFile, destination: str) -> None:
    """Save uploaded file to destination"""
    try:
        async with aiofiles.open(destination, 'wb') as f:
            content = await upload_file.read()
            await f.write(content)
    except Exception as e:
        logger.error(f"Error saving file {destination}: {e}")
        raise HTTPException(status_code=500, detail=f"Error saving file: {str(e)}")

def calculate_text_similarity(text1: str, text2: str) -> float:
    """Calculate similarity between two text strings"""
    words1 = set(text1.lower().split())
    words2 = set(text2.lower().split())

    if not words1 and not words2:
        return 1.0
    if not words1 or not words2:
        return 0.0

    intersection = words1.intersection(words2)
    union = words1.union(words2)

    return len(intersection) / len(union)

# def calculate_overall_verification(liveness_result: Dict, face_match_result: Dict, ref_doc_match: Optional[Dict]) -> bool:
#     """Calculate overall verification status"""
#     checks_passed = 0
#     total_checks = 0

#     # Liveness check (weight: 2)
#     total_checks += 2
#     if liveness_result and liveness_result.get('is_live', False):
#         if liveness_result.get('confidence', 0) >= 70:
#             checks_passed += 2
#         elif liveness_result.get('confidence', 0) >= 50:
#             checks_passed += 1

#     # Face matching check (weight: 3)
#     total_checks += 3
#     if face_match_result and face_match_result.get('match', False):
#         similarity = face_match_result.get('similarity', 0)
#         if similarity >= 0.8:
#             checks_passed += 3
#         elif similarity >= 0.7:
#             checks_passed += 2
#         elif similarity >= 0.6:
#             checks_passed += 1

#     # Document comparison check (weight: 1)
#     if ref_doc_match:
#         total_checks += 1
#         if ref_doc_match.get('numbers_match', False) and ref_doc_match.get('text_similarity', 0) > 0.5:
#             checks_passed += 1

#     # Need at least 70% of weighted checks to pass
#     return checks_passed >= (total_checks * 0.7)


def calculate_overall_verification(liveness_result: Dict, face_match_result: Dict, ref_doc_match: Optional[Dict]) -> bool:
    """Calculate overall verification status (NIST-aware)"""
    checks_passed = 0
    total_checks = 0

    # Liveness (weight: 2)
    total_checks += 2
    if liveness_result and liveness_result.get('is_live', False):
        conf = float(liveness_result.get('confidence', 0))
        if conf >= 70:
            checks_passed += 2
        elif conf >= 50:
            checks_passed += 1

    # Face match (weight: 3) — prefer NIST decision + prob_genuine
    total_checks += 3
    if face_match_result:
        is_match = bool(face_match_result.get('match', False))
        p = _face_prob(face_match_result)  # 0..1
        if is_match:
            # strong if calibrated prob is high
            if p >= 0.80:
                checks_passed += 3
            elif p >= 0.70:
                checks_passed += 2
            else:
                checks_passed += 1
        else:
            # borderline non-match but decent prob can still earn partial
            if p >= 0.75:
                checks_passed += 1

    # Document comparison (weight: 1)
    if ref_doc_match:
        total_checks += 1
        if ref_doc_match.get('numbers_match', False) and ref_doc_match.get('text_similarity', 0) > 0.5:
            checks_passed += 1

    # Need at least 70% of weighted checks
    return checks_passed >= (total_checks * 0.7)


# def calculate_risk_score(liveness_result: Dict, face_match_result: Dict, ref_doc_match: Optional[Dict]) -> float:
#     """Calculate risk score (0-100, lower is better)"""
#     risk_score = 0.0

#     # Liveness risk (max 40 points)
#     if not liveness_result or not liveness_result.get('is_live', False):
#         risk_score += 40
#     else:
#         confidence = liveness_result.get('confidence', 0)
#         risk_score += max(0, 30 - (confidence * 0.3))

#     # Face matching risk (max 45 points)
#     if not face_match_result or not face_match_result.get('match', False):
#         risk_score += 45
#     else:
#         similarity = face_match_result.get('similarity', 0)
#         risk_score += max(0, 35 - (similarity * 35))

#     # Document comparison risk (max 15 points)
#     if ref_doc_match:
#         if not ref_doc_match.get('numbers_match', False):
#             risk_score += 10
#         if ref_doc_match.get('text_similarity', 0) < 0.5:
#             risk_score += 5

#     return min(100.0, max(0.0, risk_score))

def calculate_risk_score(liveness_result: Dict, face_match_result: Dict, ref_doc_match: Optional[Dict]) -> float:
    """Calculate risk score (0-100, lower is better) — NIST-aware"""
    risk = 0.0

    # Liveness (max 40)
    if not liveness_result or not liveness_result.get('is_live', False):
        risk += 40
    else:
        conf = float(liveness_result.get('confidence', 0))
        risk += max(0.0, 30.0 - (conf * 0.3))

    # Face (max 45) — use calibrated probability (higher prob → lower risk)
    if not face_match_result:
        risk += 45
    else:
        p = _face_prob(face_match_result)  # 0..1
        risk += max(0.0, 35.0 - (p * 35.0))  # p=1 → 0 risk, p=0 → +35

        # If we have FMR at operating point, give a small bonus for stricter ops
        fmr = face_match_result.get('fmr_at_threshold', None)
        if isinstance(fmr, (int, float)):
            # lower FMR is safer → shave off up to 5 points
            bonus = max(0.0, min(5.0, (0.02 - float(fmr)) * 250))  # 0.02 FMR baseline
            risk = max(0.0, risk - bonus)

    # Document comparison (max 15)
    if ref_doc_match:
        if not ref_doc_match.get('numbers_match', False):
            risk += 10
        if ref_doc_match.get('text_similarity', 0) < 0.5:
            risk += 5

    return float(min(100.0, max(0.0, risk)))


def generate_recommendations(liveness_result: Dict, face_match_result: Dict, ref_doc_match: Optional[Dict]) -> List[str]:
    """Generate actionable recommendations based on verification results"""
    recommendations = []

    # Liveness recommendations
    if not liveness_result or not liveness_result.get('is_live', False):
        if liveness_result:
            if liveness_result.get('blink_count', 0) < 2:
                recommendations.append("Insufficient blinks detected - ask user to blink naturally during recording")
            if liveness_result.get('movement_score', 0) < 20:
                recommendations.append("Limited face movement - request slight head movements during verification")
            if liveness_result.get('average_quality', 0) < 100:
                recommendations.append("Poor video quality - ensure good lighting and stable camera")
        else:
            recommendations.append("Liveness detection failed - request new video with clear face visibility")

    # Face matching recommendations
    # if not face_match_result or face_match_result.get('similarity', 0) < 0.7:
    #     recommendations.append("Low face similarity - verify document photo clarity and user identity")
    #     if face_match_result and face_match_result.get('similarity', 0) < 0.5:
    #         recommendations.append("Very low face match - manual review required")

    # Face matching recommendations (NIST-aware)
    p = _face_prob(face_match_result) if face_match_result else 0.0
    if p < 0.70:
        recommendations.append("Low calibrated face match probability — verify document photo clarity and user identity")
    if face_match_result and not face_match_result.get('match', False) and p < 0.50:
        recommendations.append("Face decision is non-match with low probability — manual review required")


    # Document recommendations
    if ref_doc_match:
        if not ref_doc_match.get('numbers_match', False):
            recommendations.append("Document numbers don't match - verify document authenticity")
        if ref_doc_match.get('text_similarity', 0) < 0.3:
            recommendations.append("Significant text differences between documents - manual verification needed")

    if not recommendations:
        recommendations.append("All verification checks passed successfully")

    return recommendations

# ---------------------------
# API Endpoints
# ---------------------------

# @app.post("/verify-face-match", response_model=Dict[str, Any])
# async def verify_face_match(
#     video_file: UploadFile = File(..., description="Video file for face extraction"),
#     document_file: UploadFile = File(..., description="Identity document with photo")
# ):
#     """
#     Face matching between video and document photo
#     """
#     temp_files = []

#     try:
#         # Validate file types
#         if not video_file.content_type.startswith('video/'):
#             raise HTTPException(status_code=400, detail="Invalid video file format")

#         if not document_file.content_type.startswith('image/'):
#             raise HTTPException(status_code=400, detail="Invalid document image format")

#         # Create temporary files
#         video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
#         doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
#         temp_files.extend([video_path, doc_path])

#         # Save files
#         await save_upload_file(video_file, video_path)
#         await save_upload_file(document_file, doc_path)

#         # Process video
#         frames, error = video_processor.extract_frames_from_video(video_path)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Video processing failed: {error}")

#         # Get best frame
#         best_frame, frame_index = video_processor.get_best_frame(frames)
#         if best_frame is None:
#             raise HTTPException(status_code=400, detail="No suitable face found in video")

#         # Extract face encoding from video
#         video_encoding, error = face_matcher.extract_face_encodings(best_frame)
#         if error:
#             # raise HTTPException(status_code=400, detail=f"Video face extraction failed: {error}")
#             fallback_indices = list(range(0, min(len(frames), 15)))  # first 15 sampled frames
#             got = None
#             for idx in fallback_indices:
#                 enc, err2 = face_matcher.extract_face_encodings(frames[idx])
#                 if enc is not None:
#                     video_encoding, error = enc, None
#                     frame_index = idx  # update to the frame that worked
#                     got = True
#                     break
#             if not got:
#                 raise HTTPException(status_code=400, detail=f"Video face extraction failed: {error}")

#         # Process document
#         doc_image = cv2.imread(doc_path)
#         if doc_image is None:
#             raise HTTPException(status_code=400, detail="Could not read document image")

#         # Extract face from document
#         doc_face, error = doc_processor.extract_face_from_document(doc_image)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Document face extraction failed: {error}")

#         # Extract face encoding from document
#         doc_encoding, error = face_matcher.extract_face_encodings(doc_face)
#         if error:
#             raise HTTPException(status_code=400, detail=f"Document face encoding failed: {error}")

#         # Compare faces
#         match_result = face_matcher.compare_faces(video_encoding, doc_encoding)

#         result = {
#             "verification_id": str(uuid.uuid4()),
#             "timestamp": datetime.now().isoformat(),
#             "face_matching": {
#                 "match": match_result["match"],
#                 "similarity": match_result["similarity"],
#                 "cosine_similarity": match_result["cosine_similarity"],
#                 "distance": match_result["distance"],
#                 "confidence": match_result["confidence"],
#                 "confidence_score": match_result["confidence_score"],
#                 "video_face_detected": True,
#                 "document_face_detected": True,
#                 "selected_frame_index": frame_index
#             },
#             "processing_info": {
#                 "total_frames_processed": len(frames),
#                 "video_duration_estimate": len(frames) / 30,  # Assuming 30fps
#                 "document_processed": True
#             }
#         }

#         return JSONResponse(content=jsonable_encoder(result))

#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Face matching verification error: {e}")
#         raise HTTPException(status_code=500, detail=f"Face matching failed: {str(e)}")

#     finally:
#         # Cleanup temporary files
#         for temp_file in temp_files:
#             try:
#                 if os.path.exists(temp_file):
#                     os.remove(temp_file)
#             except Exception as e:
#                 logger.warning(f"Could not remove temp file {temp_file}: {e}")



@app.post("/verify-face-match", response_model=Dict[str, Any])
async def verify_face_match(
    video_file: UploadFile = File(..., description="Video file for face extraction"),
    document_file: UploadFile = File(..., description="Identity document with photo")
):
    """
    Face matching between video and document photo
    """
    temp_files = []

    try:
        # Validate file types
        if not video_file.content_type.startswith('video/'):
            raise HTTPException(status_code=400, detail="Invalid video file format")

        if not document_file.content_type.startswith('image/'):
            raise HTTPException(status_code=400, detail="Invalid document image format")

        # Create temporary files
        video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
        doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
        temp_files.extend([video_path, doc_path])

        # Save files
        await save_upload_file(video_file, video_path)
        await save_upload_file(document_file, doc_path)

        # ----------------------------
        # Process video
        # ----------------------------
        frames, error = video_processor.extract_frames_from_video(video_path)
        if error:
            raise HTTPException(status_code=400, detail=f"Video processing failed: {error}")

        # Get best frame
        best_frame, frame_index = video_processor.get_best_frame(frames)
        if best_frame is None:
            raise HTTPException(status_code=400, detail="No suitable face found in video")

        # Extract face encoding from video (with fallback across more frames)
        video_encoding, v_err = face_matcher.extract_face_encodings(best_frame)
        if video_encoding is None:
            fallback_indices = list(range(0, min(len(frames), 15)))  # first 15 sampled frames
            got = False
            for idx in fallback_indices:
                enc, err2 = face_matcher.extract_face_encodings(frames[idx])
                if enc is not None:
                    video_encoding, v_err = enc, None
                    frame_index = idx  # update to the frame that worked
                    got = True
                    break
            if not got:
                raise HTTPException(status_code=400, detail=f"Video face extraction failed: {v_err or 'No face detected'}")

        # ----------------------------
        # Process document
        # ----------------------------
        doc_image = cv2.imread(doc_path)
        if doc_image is None:
            raise HTTPException(status_code=400, detail="Could not read document image")

        # Try to extract a face crop from the document
        doc_face, doc_face_err = doc_processor.extract_face_from_document(doc_image)

        # Try encoding the cropped face first; then fall back to full image (and rotations)
        doc_encoding = None
        doc_face_detected = False
        doc_errors: List[str] = []

        # 1) Encode from extracted crop
        if doc_face is not None:
            enc, enc_err = face_matcher.extract_face_encodings(doc_face)
            if enc is not None:
                doc_encoding = enc
                doc_face_detected = True
            else:
                doc_errors.append(f"crop: {enc_err}")

        # 2) Fallback: encode from full document
        if doc_encoding is None:
            enc2, err2 = face_matcher.extract_face_encodings(doc_image)
            if enc2 is not None:
                doc_encoding = enc2
                doc_face_detected = True
            else:
                doc_errors.append(f"full: {err2}")

                # 3) Extra fallback: try rotated versions of the document
                rotations = [
                    (cv2.ROTATE_90_CLOCKWISE, "rot90"),
                    (cv2.ROTATE_180, "rot180"),
                    (cv2.ROTATE_90_COUNTERCLOCKWISE, "rot270"),
                ]
                for flag, name in rotations:
                    rotated = cv2.rotate(doc_image, flag)
                    enc3, err3 = face_matcher.extract_face_encodings(rotated)
                    if enc3 is not None:
                        doc_encoding = enc3
                        doc_face_detected = True
                        break
                    else:
                        doc_errors.append(f"{name}: {err3}")

        if doc_encoding is None:
            if doc_face_err:
                doc_errors.insert(0, f"extract: {doc_face_err}")
            raise HTTPException(
                status_code=400,
                detail=f"Document face encoding failed: {'; '.join([e for e in doc_errors if e]) or 'No face detected'}"
            )

        # ----------------------------
        # Compare faces
        # ----------------------------
        # match_result = face_matcher.compare_faces(video_encoding, doc_encoding)

        # result = {
        #     "verification_id": str(uuid.uuid4()),
        #     "timestamp": datetime.now().isoformat(),
        #     "face_matching": {
        #         "match": match_result["match"],
        #         "similarity": match_result["similarity"],
        #         "cosine_similarity": match_result["cosine_similarity"],
        #         "distance": match_result["distance"],
        #         "confidence": match_result["confidence"],
        #         "confidence_score": match_result["confidence_score"],
        #         "video_face_detected": True,
        #         "document_face_detected": bool(doc_face_detected),
        #         "selected_frame_index": int(frame_index)
        #     },
        #     "processing_info": {
        #         "total_frames_processed": int(len(frames)),
        #         "video_duration_estimate": (len(frames) / 30.0),  # Assuming 30fps
        #         "document_processed": True
        #     }
        # }

        match_result = face_matcher.compare_faces(video_encoding, doc_encoding)

        result = {
            "verification_id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "face_matching": {
                "match": match_result["match"],
                "distance": match_result["distance"],
                "cosine_similarity": match_result["cosine_similarity"],
                # Backwards-friendly field (0..1); prefer prob_genuine in new clients
                "similarity": match_result.get("normalized_similarity", None),
                # NIST-style new fields
                "decision_threshold": match_result["decision_threshold"],
                "fmr_at_threshold": match_result["fmr_at_threshold"],
                "fnmr_at_threshold": match_result["fnmr_at_threshold"],
                "prob_genuine": match_result["prob_genuine"],
                "confidence": match_result["confidence_level"],                 # textual
                "confidence_score": round(match_result["prob_genuine"] * 100, 2),  # numeric %
                "video_face_detected": True,
                "document_face_detected": bool(doc_face_detected),
                "selected_frame_index": int(frame_index)
            },
            "processing_info": {
                "total_frames_processed": int(len(frames)),
                "video_duration_estimate": (len(frames) / 30.0),
                "document_processed": True
            }
        }

        return JSONResponse(content=jsonable_encoder(result))

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Face matching verification error: {e}")
        raise HTTPException(status_code=500, detail=f"Face matching failed: {str(e)}")

    finally:
        # Cleanup temporary files
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception as e:
                logger.warning(f"Could not remove temp file {temp_file}: {e}")


@app.post("/verify-document-match", response_model=Dict[str, Any])
async def verify_document_match(
    video_document: UploadFile = File(..., description="Document shown in video"),
    reference_document: UploadFile = File(..., description="Reference document file")
):
    """
    Compare documents shown in video vs reference document
    """
    temp_files = []

    try:
        # Validate file types
        if not video_document.content_type.startswith('image/'):
            raise HTTPException(status_code=400, detail="Invalid video document format")

        if not reference_document.content_type.startswith('image/'):
            raise HTTPException(status_code=400, detail="Invalid reference document format")

        # Create temporary files
        video_doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
        ref_doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
        temp_files.extend([video_doc_path, ref_doc_path])

        # Save files
        await save_upload_file(video_document, video_doc_path)
        await save_upload_file(reference_document, ref_doc_path)

        # Process video document
        video_doc_image = cv2.imread(video_doc_path)
        video_doc_text, video_ocr_results = doc_processor.extract_text_from_image(video_doc_image)
        video_doc_type = doc_processor.identify_document_type(video_doc_text)
        video_doc_numbers = doc_processor.validate_document_number(video_doc_text, video_doc_type)

        # Process reference document
        ref_doc_image = cv2.imread(ref_doc_path)
        ref_doc_text, ref_ocr_results = doc_processor.extract_text_from_image(ref_doc_image)
        ref_doc_type = doc_processor.identify_document_type(ref_doc_text)
        ref_doc_numbers = doc_processor.validate_document_number(ref_doc_text, ref_doc_type)

        # Compare documents
        text_similarity = calculate_text_similarity(video_doc_text, ref_doc_text)
        numbers_match = bool(set(video_doc_numbers) & set(ref_doc_numbers)) if video_doc_numbers and ref_doc_numbers else False
        type_match = video_doc_type == ref_doc_type and video_doc_type != 'unknown'

        # Overall document similarity
        overall_similarity = _calculate_document_similarity(
            text_similarity, numbers_match, type_match, video_ocr_results, ref_ocr_results
        )

        result = {
            "verification_id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "video_document": {
                "document_type": video_doc_type,
                "extracted_text": video_doc_text[:500],
                "document_numbers": video_doc_numbers,
                "ocr_confidence": (sum([r[2] for r in video_ocr_results]) / len(video_ocr_results)) if video_ocr_results else 0
            },
            "reference_document": {
                "document_type": ref_doc_type,
                "extracted_text": ref_doc_text[:500],
                "document_numbers": ref_doc_numbers,
                "ocr_confidence": (sum([r[2] for r in ref_ocr_results]) / len(ref_ocr_results)) if ref_ocr_results else 0
            },
            "comparison_result": {
                "documents_match": overall_similarity > 0.7,
                "text_similarity": text_similarity,
                "numbers_match": numbers_match,
                "document_types_match": type_match,
                "overall_similarity": overall_similarity,
                "matching_numbers": list(set(video_doc_numbers) & set(ref_doc_numbers)),
                "confidence_level": _get_similarity_confidence_level(overall_similarity)
            }
        }

        return JSONResponse(content=jsonable_encoder(result))

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Document matching error: {e}")
        raise HTTPException(status_code=500, detail=f"Document matching failed: {str(e)}")

    finally:
        # Cleanup temporary files
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception as e:
                logger.warning(f"Could not remove temp file {temp_file}: {e}")

@app.post("/complete-verification", response_model=Dict[str, Any])
async def complete_verification(
    video_file: UploadFile = File(..., description="Video file for liveness and face verification"),
    document_file: UploadFile = File(..., description="Identity document with photo"),
    reference_document: Optional[UploadFile] = File(None, description="Optional reference document for comparison")
):
    """
    Complete eKYC verification pipeline
    - Video liveness detection
    - Face matching between video and document
    - Document analysis and validation
    - Optional document comparison
    """
    temp_files = []

    try:
        # Validate file types
        if not video_file.content_type.startswith('video/'):
            raise HTTPException(status_code=400, detail="Invalid video file format")

        if not document_file.content_type.startswith('image/'):
            raise HTTPException(status_code=400, detail="Invalid document image format")

        # Create temporary files
        video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
        doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
        temp_files.extend([video_path, doc_path])

        # Save uploaded files
        await save_upload_file(video_file, video_path)
        await save_upload_file(document_file, doc_path)

        logger.info(f"Processing verification for files: {video_file.filename}, {document_file.filename}")

        # Step 1: Process video for liveness and face extraction
        frames, error = video_processor.extract_frames_from_video(video_path)
        if error:
            raise HTTPException(status_code=400, detail=f"Video processing failed: {error}")

        # Perform liveness detection
        liveness_result, error = video_processor.detect_liveness(frames)
        if error:
            raise HTTPException(status_code=400, detail=f"Liveness detection failed: {error}")

        # Get best frame for face matching
        best_frame, frame_index = video_processor.get_best_frame(frames)
        if best_frame is None:
            raise HTTPException(status_code=400, detail="No suitable frame found in video")

        # Extract face encoding from video
        video_encoding, error = face_matcher.extract_face_encodings(best_frame)
        video_face_detected = video_encoding is not None

        # Step 2: Process document
        doc_image = cv2.imread(doc_path)
        if doc_image is None:
            raise HTTPException(status_code=400, detail="Could not read document image")

        # Extract text from document
        doc_text, ocr_results = doc_processor.extract_text_from_image(doc_image)
        doc_type = doc_processor.identify_document_type(doc_text)
        doc_numbers = doc_processor.validate_document_number(doc_text, doc_type)

        # Extract face from document
        doc_face, error = doc_processor.extract_face_from_document(doc_image)
        doc_encoding = None
        doc_face_detected = False

        if doc_face is not None:
            doc_encoding, error = face_matcher.extract_face_encodings(doc_face)
            doc_face_detected = doc_encoding is not None

        # Step 3: Compare faces
        if video_face_detected and doc_face_detected:
            face_match_result = face_matcher.compare_faces(video_encoding, doc_encoding)
        else:
            face_match_result = {
                "match": False,
                "similarity": 0.0,
                "cosine_similarity": 0.0,
                "distance": 1.0,
                "confidence": "N/A",
                "confidence_score": 0.0
            }

        # Step 4: Process reference document (if provided)
        ref_doc_match = None
        if reference_document:
            if not reference_document.content_type.startswith('image/'):
                raise HTTPException(status_code=400, detail="Invalid reference document format")

            ref_doc_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.jpg"
            temp_files.append(ref_doc_path)

            await save_upload_file(reference_document, ref_doc_path)

            ref_doc_image = cv2.imread(ref_doc_path)
            ref_doc_text, ref_ocr_results = doc_processor.extract_text_from_image(ref_doc_image)
            ref_doc_type = doc_processor.identify_document_type(ref_doc_text)
            ref_doc_numbers = doc_processor.validate_document_number(ref_doc_text, ref_doc_type)

            # Compare documents
            text_similarity = calculate_text_similarity(doc_text, ref_doc_text)
            numbers_match = bool(set(doc_numbers) & set(ref_doc_numbers)) if doc_numbers and ref_doc_numbers else False

            ref_doc_match = {
                "text_similarity": text_similarity,
                "numbers_match": numbers_match,
                "document_types_match": doc_type == ref_doc_type,
                "extracted_numbers_video": doc_numbers,
                "extracted_numbers_reference": ref_doc_numbers,
                "matching_numbers": list(set(doc_numbers) & set(ref_doc_numbers)),
                "overall_similarity": _calculate_document_similarity(
                    text_similarity, numbers_match, doc_type == ref_doc_type, ocr_results, ref_ocr_results
                )
            }

        # Step 5: Calculate overall verification results
        overall_passed = calculate_overall_verification(liveness_result, face_match_result, ref_doc_match)
        risk_score = calculate_risk_score(liveness_result, face_match_result, ref_doc_match)
        recommendations = generate_recommendations(liveness_result, face_match_result, ref_doc_match)

        # Compile final result
        verification_result = {
            "verification_id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "status": "completed",
            "liveness_detection": liveness_result,
            "face_matching": {
                "video_face_detected": video_face_detected,
                "document_face_detected": doc_face_detected,
                "faces_match": face_match_result["match"],
                "similarity_score": face_match_result["similarity"],
                "cosine_similarity": face_match_result["cosine_similarity"],
                "confidence": face_match_result["confidence"],
                "confidence_score": face_match_result["confidence_score"],
                "selected_frame_index": frame_index
            },
            "document_analysis": {
                "document_type": doc_type,
                "extracted_text": doc_text[:500],  # Limit for response size
                "document_numbers": doc_numbers,
                "face_extracted_from_document": doc_face_detected,
                "ocr_confidence": (sum([result[2] for result in ocr_results]) / len(ocr_results)) if ocr_results else 0,
                "text_regions_found": len(ocr_results)
            },
            "document_comparison": ref_doc_match,
            "overall_verification": {
                "verification_passed": overall_passed,
                "risk_score": risk_score,
                "risk_level": _get_risk_level(risk_score),
                "recommendations": recommendations,
                "summary": _generate_verification_summary(overall_passed, risk_score, liveness_result, face_match_result)
            },
            "processing_metadata": {
                "total_frames_analyzed": len(frames),
                "processing_time_estimate": "< 30 seconds",
                "algorithms_used": ["face_recognition", "dlib", "easyocr", "opencv"]
            }
        }

        return JSONResponse(content=jsonable_encoder(verification_result))

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Complete verification error: {e}")
        raise HTTPException(status_code=500, detail=f"Verification failed: {str(e)}")

    finally:
        # Cleanup all temporary files
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception as e:
                logger.warning(f"Could not remove temp file {temp_file}: {e}")

@app.post("/liveness-detection", response_model=Dict[str, Any])
async def liveness_detection_only(
    video_file: UploadFile = File(..., description="Video file for liveness detection")
):
    """
    Standalone liveness detection endpoint
    """
    temp_files = []

    try:
        if not video_file.content_type.startswith('video/'):
            raise HTTPException(status_code=400, detail="Invalid video file format")

        video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
        temp_files.append(video_path)

        await save_upload_file(video_file, video_path)

        # Extract frames
        frames, error = video_processor.extract_frames_from_video(video_path)
        if error:
            raise HTTPException(status_code=400, detail=f"Video processing failed: {error}")

        # Perform liveness detection
        liveness_result, error = video_processor.detect_liveness(frames)
        if error:
            raise HTTPException(status_code=400, detail=f"Liveness detection failed: {error}")

        # Safer file size from saved path (reading the UploadFile again may be empty)
        file_size_mb = round(os.path.getsize(video_path) / (1024 * 1024), 2)

        result = {
            "verification_id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "liveness_result": liveness_result,
            "video_info": {
                "frames_processed": len(frames),
                "file_size_mb": file_size_mb
            }
        }

        return JSONResponse(content=jsonable_encoder(result))

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Liveness detection error: {e}")
        raise HTTPException(status_code=500, detail=f"Liveness detection failed: {str(e)}")

    finally:
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception as e:
                logger.warning(f"Could not remove temp file {temp_file}: {e}")

# ---------------------------
# Helper methods for main.py
# ---------------------------

def _calculate_document_similarity(text_sim: float, numbers_match: bool, type_match: bool,
                                   ocr1_results: List, ocr2_results: List) -> float:
    """Calculate overall document similarity score"""
    # Base similarity from text
    similarity = text_sim * 0.4

    # Number matching bonus
    if numbers_match:
        similarity += 0.3

    # Document type matching bonus
    if type_match:
        similarity += 0.2

    # OCR confidence bonus
    if ocr1_results and ocr2_results:
        avg_conf1 = sum([r[2] for r in ocr1_results]) / len(ocr1_results)
        avg_conf2 = sum([r[2] for r in ocr2_results]) / len(ocr2_results)
        conf_bonus = min(avg_conf1, avg_conf2) * 0.1
        similarity += conf_bonus

    return min(1.0, similarity)

def _get_similarity_confidence_level(similarity: float) -> str:
    """Get confidence level for document similarity"""
    if similarity >= 0.8:
        return "Very High"
    elif similarity >= 0.6:
        return "High"
    elif similarity >= 0.4:
        return "Medium"
    elif similarity >= 0.2:
        return "Low"
    else:
        return "Very Low"

def _get_risk_level(risk_score: float) -> str:
    """Convert risk score to risk level"""
    if risk_score <= 20:
        return "Low Risk"
    elif risk_score <= 40:
        return "Medium Risk"
    elif risk_score <= 60:
        return "High Risk"
    else:
        return "Very High Risk"

def _generate_verification_summary(passed: bool, risk_score: float, liveness: Dict, face_match: Dict) -> str:
    """Generate human-readable verification summary"""
    if passed and risk_score <= 30:
        return "Verification successful - High confidence in user identity"
    elif passed and risk_score <= 50:
        return "Verification passed - Medium confidence, some minor concerns"
    elif not passed and risk_score <= 60:
        return "Verification failed - Manual review recommended"
    else:
        return "Verification failed - High risk of fraud detected"

def _generate_debug_recommendations(frame_analysis: List, processing_result: Dict) -> List[str]:
    """Generate debugging recommendations"""
    recommendations = []

    if not frame_analysis:
        recommendations.append("No frames could be analyzed - check if video file is valid")
        return recommendations

    # Check detection rates
    detection_rates: Dict[str, List[bool]] = {}
    for frame in frame_analysis:
        for method, result in frame['detection_results'].items():
            if method not in detection_rates:
                detection_rates[method] = []
            detection_rates[method].append(result['faces_found'] > 0)

    for method, results in detection_rates.items():
        success_rate = sum(results) / len(results)
        if success_rate == 0:
            recommendations.append(f"No faces detected with {method} parameters")
        elif success_rate < 0.5:
            recommendations.append(f"Low face detection rate ({success_rate:.1%}) with {method} parameters")

    # Check quality issues
    avg_blur = float(np.mean([f['blur_score'] for f in frame_analysis]))
    avg_brightness = float(np.mean([f['brightness'] for f in frame_analysis]))

    if avg_blur < 50:
        recommendations.append(f"Video appears blurry (avg blur score: {avg_blur:.1f}) - try better lighting or stable recording")

    if avg_brightness < 50:
        recommendations.append(f"Video is too dark (avg brightness: {avg_brightness:.1f}) - increase lighting")
    elif avg_brightness > 200:
        recommendations.append(f"Video is overexposed (avg brightness: {avg_brightness:.1f}) - reduce lighting")

    # Check processing results
    if processing_result.get('frames_extracted', 0) == 0:
        recommendations.append("No frames passed quality checks - consider lowering quality thresholds")

    if not processing_result.get('best_frame_found', False):
        recommendations.append("No best frame could be selected - try recording with face more centered")

    if not processing_result.get('face_encoding_success', False):
        recommendations.append("Face encoding failed - ensure clear, front-facing face in video")

    if not recommendations:
        recommendations.append("Video analysis completed successfully - no issues detected")

    return recommendations

def _face_prob(face_match_result: Dict[str, Any]) -> float:
    """
    Prefer calibrated prob_genuine (NIST-style).
    Fallback to normalized_similarity (0..1) if prob_genuine is missing.
    """
    if not face_match_result:
        return 0.0
    if 'prob_genuine' in face_match_result and face_match_result['prob_genuine'] is not None:
        return float(face_match_result['prob_genuine'])
    # legacy fallback
    if 'normalized_similarity' in face_match_result and face_match_result['normalized_similarity'] is not None:
        return float(face_match_result['normalized_similarity'])
    # last resort: try 'similarity' if old shape comes through
    return float(face_match_result.get('similarity', 0.0))


@app.post("/debug-video-analysis", response_model=Dict[str, Any])
async def debug_video_analysis(
    video_file: UploadFile = File(..., description="Video file for debugging")
):
    """
    Debug endpoint to analyze video processing step by step
    """
    temp_files = []

    try:
        if not video_file.content_type.startswith('video/'):
            raise HTTPException(status_code=400, detail="Invalid video file format")

        video_path = f"{tempfile.gettempdir()}/{uuid.uuid4()}.mp4"
        temp_files.append(video_path)

        await save_upload_file(video_file, video_path)

        # Extract frames with detailed analysis
        cap = cv2.VideoCapture(video_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)

        frame_analysis = []
        frame_count = 0

        # Analyze first 10 frames in detail
        while frame_count < min(10, total_frames):
            ret, frame = cap.read()
            if not ret:
                break

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            # Try different face detection parameters
            detection_results = {}

            params_to_test = [
                {'name': 'strict', 'scaleFactor': 1.3, 'minNeighbors': 5, 'minSize': (50, 50)},
                {'name': 'medium', 'scaleFactor': 1.1, 'minNeighbors': 3, 'minSize': (30, 30)},
                {'name': 'lenient', 'scaleFactor': 1.05, 'minNeighbors': 2, 'minSize': (20, 20)},
            ]

            for params in params_to_test:
                faces = video_processor.face_cascade.detectMultiScale(
                    gray,
                    scaleFactor=params['scaleFactor'],
                    minNeighbors=params['minNeighbors'],
                    minSize=params['minSize']
                )
                detection_results[params['name']] = {
                    'faces_found': int(len(faces)),
                    'face_sizes': [{'width': int(w), 'height': int(h), 'area': int(w*h)} for x, y, w, h in faces]
                }

            # Quality metrics
            blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()
            brightness = np.mean(gray)

            frame_analysis.append({
                'frame_number': int(frame_count),
                'blur_score': float(blur_score),
                'brightness': float(brightness),
                'detection_results': detection_results,
                'frame_shape': list(frame.shape)
            })

            frame_count += 1

        cap.release()

        # Now test our standard processing
        frames, error = video_processor.extract_frames_from_video(video_path)
        processing_result: Dict[str, Any] = {}

        if frames:
            best_frame, best_index = video_processor.get_best_frame(frames)

            processing_result = {
                'frames_extracted': int(len(frames)),
                'best_frame_index': int(best_index),
                'best_frame_found': bool(best_frame is not None)
            }

            if best_frame is not None:
                # Try face encoding on best frame
                try:
                    encoding, encoding_error = face_matcher.extract_face_encodings(best_frame)
                    processing_result['face_encoding_success'] = bool(encoding is not None)
                    processing_result['encoding_error'] = encoding_error
                except Exception as e:
                    processing_result['face_encoding_success'] = False
                    processing_result['encoding_error'] = str(e)
        else:
            processing_result = {
                'frames_extracted': 0,
                'extraction_error': error
            }

        result = {
            "debug_id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "video_info": {
                "total_frames": int(total_frames),
                "fps": float(fps) if fps else 0.0,
                "filename": video_file.filename,
                "content_type": video_file.content_type
            },
            "frame_by_frame_analysis": frame_analysis,
            "processing_pipeline_result": processing_result,
            "recommendations": _generate_debug_recommendations(frame_analysis, processing_result)
        }

        return JSONResponse(content=jsonable_encoder(result))

    except Exception as e:
        logger.error(f"Debug analysis error: {e}")
        raise HTTPException(status_code=500, detail=f"Debug analysis failed: {str(e)}")

    finally:
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception as e:
                logger.warning(f"Could not remove temp file {temp_file}: {e}")

# ---------------------------
# Health & Root endpoints
# ---------------------------

@app.get("/health", response_model=Dict[str, Any])
async def health():
    """Health check endpoint with system status"""
    try:
        # Test core components
        test_image = np.zeros((100, 100, 3), dtype=np.uint8)

        # Test face detection
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        _ = face_cascade.detectMultiScale(test_image)

        # Test OCR
        _ = doc_processor.ocr_reader.readtext(test_image)

        return JSONResponse(content=jsonable_encoder({
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "components": {
                "face_detection": "operational",
                "ocr_engine": "operational",
                "liveness_detector": "operational" if video_processor.liveness_detector.predictor else "limited",
                "face_matching": "operational"
            },
            "version": "2.0.0"
        }))
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JSONResponse(content=jsonable_encoder({
            "status": "degraded",
            "timestamp": datetime.now().isoformat(),
            "error": str(e)
        }))

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return JSONResponse(content=jsonable_encoder({
        "message": "eKYC Fraud Detection API",
        "version": "2.0.0",
        "endpoints": {
            "complete_verification": "POST /complete-verification - Full eKYC pipeline",
            "face_matching": "POST /verify-face-match - Face matching only",
            "document_comparison": "POST /verify-document-match - Document comparison only",
            "liveness_detection": "POST /liveness-detection - Liveness detection only",
            "debug_video": "POST /debug-video-analysis - Debug video analysis pipeline",
            "health": "GET /health - System health check"
        },
        "features": [
            "Advanced liveness detection",
            "High-accuracy face matching",
            "Multi-document support",
            "OCR with preprocessing",
            "Risk scoring and recommendations"
        ]
    }))

if __name__ == "__main__":
    import uvicorn

    # Ensure temp directory exists
    os.makedirs(tempfile.gettempdir(), exist_ok=True)

    logger.info("Starting eKYC FastAPI server...")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=True,  # Remove in production
        log_level="info"
    )
