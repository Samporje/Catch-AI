import asyncio
import os
import shutil
from pathlib import Path
from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import uvicorn
from .detection import TextDetection, ImageDetection, VideoDetection

app = FastAPI(title="AI Content Detector")

# Get base directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Mount static files
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

# Templates
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

# Initialize Detectors (Global State)
# These will start loading in background immediately
text_detector = TextDetection()
image_detector = ImageDetection()
# Video detector reuses image detector logic
video_detector = VideoDetection()
video_detector.image_detector = image_detector

# Endpoint removed as per user request

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("home.html", {"request": request})

@app.get("/text", response_class=HTMLResponse)
async def read_text(request: Request):
    return templates.TemplateResponse("detector.html", {"request": request, "type": "Text", "inputType": "textarea"})

@app.get("/image", response_class=HTMLResponse)
async def read_image(request: Request):
    return templates.TemplateResponse("detector.html", {"request": request, "type": "Image", "inputType": "file", "accept": "image/*"})

@app.get("/video", response_class=HTMLResponse)
async def read_video(request: Request):
    return templates.TemplateResponse("detector.html", {"request": request, "type": "Video", "inputType": "file", "accept": "video/*"})

@app.post("/api/analyze")
async def analyze_content(
    type: str = Form(...),
    text: str = Form(None),
    file: UploadFile = File(None)
):
    result = {"is_ai": False, "confidence": 0, "message": "Processing failed"}
    
    try:
        if type == "Text":
            if text:
                result = text_detector.analyze(text)
            else:
                result = {"is_ai": False, "confidence": 0, "message": "No input provided"}
                
        elif type == "Image":
            if file:
                # Essential: Reset file pointer to beginning
                await file.seek(0)
                
                # Save temp file
                temp_path = f"temp_{file.filename}"
                with open(temp_path, "wb") as buffer:
                    shutil.copyfileobj(file.file, buffer)
                
                result = image_detector.analyze(temp_path)
                
                # Cleanup
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            else:
                result = {"is_ai": False, "confidence": 0, "message": "No file uploaded"}
                
        elif type == "Video":
             if file:
                # Essential: Reset file pointer
                await file.seek(0)
                
                # Save temp file
                temp_path = f"temp_{file.filename}"
                with open(temp_path, "wb") as buffer:
                    shutil.copyfileobj(file.file, buffer)
                
                result = video_detector.analyze(temp_path)
                
                # Cleanup
                if os.path.exists(temp_path):
                    os.remove(temp_path)
             else:
                result = {"is_ai": False, "confidence": 0, "message": "No file uploaded"}
                
    except Exception as e:
        print(f"Analysis Error: {e}")
        result = {"is_ai": False, "confidence": 0, "message": f"Error: {str(e)}"}
    
    # FORMAT RESPONSE FOR UI AND API COMPATIBILITY
    # User requested: {"label": "AI/Human", "score": float}
    # Frontend needs: {"is_ai": bool, "confidence": float}
    
    final_score = result.get('confidence', 0)
    is_ai = result.get('is_ai', False)
    label = "AI-Generated" if is_ai else "Human-Written"
    
    return {
        "is_ai": is_ai,
        "confidence": final_score,
        "message": result.get('message', ''),
        "label": label,
        "score": final_score
    }

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
