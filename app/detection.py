import os
import torch
import numpy as np
import cv2
import threading
from transformers import AutoTokenizer, AutoModelForSequenceClassification, pipeline, PegasusForConditionalGeneration, PegasusTokenizer
from PIL import Image
import traceback

# --- Text Detection (Mission: High Perplexity Detection) ---
class TextDetection:
    def __init__(self):
        self.classifier = None
        self.loading = True
        self.lock = threading.Lock()
        
        # Start background loading
        thread = threading.Thread(target=self._load_model)
        thread.daemon = True
        thread.start()

    def _load_model(self):
        try:
            print("[Text] Loading Hello-SimpleAI/chatgpt-detector-roberta...")
            model_name = "Hello-SimpleAI/chatgpt-detector-roberta"
            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            self.model = AutoModelForSequenceClassification.from_pretrained(model_name)
            self.classifier = pipeline("text-classification", model=self.model, tokenizer=self.tokenizer)
            with self.lock:
                self.loading = False
            print("[Text] Model Loaded Successfully!")
        except Exception as e:
            print(f"[Text] Load Error: {e}")
            with self.lock:
                self.loading = False

    def analyze(self, text: str):
        if not text:
            return {"is_ai": False, "confidence": 0, "message": "No input provided"}
        
        with self.lock:
            if self.loading:
                 return {"is_ai": False, "confidence": 0, "message": "Model Loading... (Please wait)"}
            if not self.classifier:
                 return {"is_ai": False, "confidence": 0, "message": "Model Failed to Load"}

        try:
            # Analyze
            # Truncate to 512 tokens
            results = self.classifier(text[:512])
            result = results[0]
            label = result['label']
            score = result['score']

            # Map Label/Score to AI Probability (0-100)
            # 'Fake' / 'ChatGPT' = AI
            # 'Real' / 'Human' = Human
            if label.lower() in ['fake', 'chatgpt', 'ai']:
                ai_prob = score * 100
            else:
                ai_prob = (1 - score) * 100

            is_ai = ai_prob > 50
            confidence = round(ai_prob if is_ai else 100 - ai_prob, 2)
            
            message = "AI Content Detected" if is_ai else "Human Content Detected"
            if ai_prob > 90: message = "High Confidence AI Content"
            elif ai_prob < 10: message = "High Confidence Human Content"

            return {
                "is_ai": bool(is_ai),
                "confidence": confidence,
                "message": message,
                "raw_label": label, # For debugging
                "raw_score": score
            }
        except Exception as e:
            print(f"[Text] Analysis Error: {e}")
            return {"is_ai": False, "confidence": 0, "message": "Analysis Error"}

# --- Image Detection (Mission: CIFAKE ViT) ---
class ImageDetection:
    def __init__(self):
        self.pipe = None
        self.loading = True
        self.lock = threading.Lock()
        
        thread = threading.Thread(target=self._load_model)
        thread.daemon = True
        thread.start()

    def _load_model(self):
        try:
            print("[Image] Loading ViT Model (umm-maybe/AI-image-detector)...")
            # Using umm-maybe as dima806 is currently unavailable (401)
            model_name = "umm-maybe/AI-image-detector"
            self.pipe = pipeline("image-classification", model=model_name)
            with self.lock:
                self.loading = False
            print("[Image] Model Loaded Successfully!")
        except Exception as e:
            print(f"[Image] Load Error: {e}")
            with self.lock:
                self.loading = False

    def analyze(self, image_path):
        with self.lock:
             if self.loading: return {"is_ai": False, "confidence": 0, "message": "Model Loading..."}
             if not self.pipe: return {"is_ai": False, "confidence": 0, "message": "Model Failed"}

        try:
            image = Image.open(image_path)
            if image.mode != "RGB":
                image = image.convert("RGB")

            # Results: [{'score': 0.99, 'label': 'fake'}, {'score': 0.01, 'label': 'real'}]
            results = self.pipe(image)
            
            ai_score = 0.0
            # Debug: Print labels to help diagnose
            print(f"[Image Debug] Results: {results}")

            for res in results:
                label = res['label'].lower()
                # Check for AI-indicative labels
                if any(x in label for x in ['fake', 'ai', 'artificial', 'generated', 'synthetic']):
                    ai_score = res['score'] * 100
                    break
                # Check for Human-indicative labels (Fallback if 'fake' not found first)
                if any(x in label for x in ['real', 'human', 'authentic', 'photograph']):
                    ai_score = (1 - res['score']) * 100
                    break
            
            # If standard labels failed, check for binary classifier "Label 0/1"
            # Some models use LABEL_0 / LABEL_1. 
            # Dima806: 'fake' (0) / 'real' (1) usually. 
            # If we still have 0.0 and no "real" label was found, we might have missed it.
            
            is_ai = ai_score > 50
            confidence = round(ai_score if is_ai else 100 - ai_score, 2)
            
            return {
                "is_ai": bool(is_ai),
                "confidence": confidence,
                "message": "AI-Generated Image" if is_ai else "Real Image",
                "raw_score": ai_score # Pass raw score for video averaging
            }

        except Exception as e:
            print(f"[Image] Analysis Error: {e}")
            traceback.print_exc()
            return {"is_ai": False, "confidence": 0, "message": f"Error: {str(e)}"} # Return 0 confidence on error

# --- Video Detection (Mission: 10-Frame Average) ---
class VideoDetection:
    def __init__(self):
        self.image_detector = ImageDetection()

    def analyze(self, video_path):
        cap = cv2.VideoCapture(video_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        if total_frames <= 0:
             return {"is_ai": False, "confidence": 0, "message": "Invalid Video"}
             
        # Extract exactly 10 frames
        # If video is short, use all frames check
        num_frames = 10
        if total_frames < num_frames:
            frame_indices = np.arange(0, total_frames)
        else:
            frame_indices = np.linspace(0, total_frames - 1, num_frames, dtype=int)
            
        ai_scores = []
        
        try:
            for i in frame_indices:
                cap.set(cv2.CAP_PROP_POS_FRAMES, i)
                ret, frame = cap.read()
                if not ret: continue
                
                # Convert to PIL
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                pil_img = Image.fromarray(frame_rgb)
                
                temp_frame = f"temp_frame_{i}.jpg"
                pil_img.save(temp_frame)
                
                result = self.image_detector.analyze(temp_frame)
                
                # Check for loading/error
                if result.get('message') == "Model Loading...":
                     if os.path.exists(temp_frame): os.remove(temp_frame)
                     return {"is_ai": False, "confidence": 0, "message": "Model Loading..."}

                # Use raw AI score (0-100 where 100 is AI)
                score = result.get('raw_score', 0)
                ai_scores.append(score)
                
                if os.path.exists(temp_frame):
                    os.remove(temp_frame)
            
            if not ai_scores:
                return {"is_ai": False, "confidence": 0, "message": "No frames analyzed"}
            
            # Mean Confidence
            avg_ai_score = sum(ai_scores) / len(ai_scores)
            is_ai = avg_ai_score > 50
            confidence = round(avg_ai_score if is_ai else 100 - avg_ai_score, 2)
            
            return {
                "is_ai": bool(is_ai),
                "confidence": confidence,
                "message": "AI-Generated Video" if is_ai else "Real Video"
            }
            
        except Exception as e:
            print(f"[Video] Error: {e}")
            traceback.print_exc()
            return {"is_ai": False, "confidence": 0, "message": "Video Error"}
        finally:
            cap.release()

# --- End of Detection Classes ---
