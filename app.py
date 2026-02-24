from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def home():
    return {"message": "Catch-AI app is running successfully 🚀"}