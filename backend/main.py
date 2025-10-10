from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.api_route("/api/top-10-stocks", methods=["GET", "HEAD"])
def get_top_10_stocks():
    return [{"symbol": "TEST", "name": "Test Stock", "price": 100, "change": 1, "prediction": "Buy"}]

@app.get("/health")
def health_check():
    return {"status": "ok"}