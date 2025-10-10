from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from typing import List
from pydantic import BaseModel

class Stock(BaseModel):
    symbol: str
    name: str
    price: float
    change: float
    prediction: str

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/top-10-stocks", response_model=List[Stock])
def get_top_10_stocks():
    return [{"symbol": "TEST", "name": "Test Stock", "price": 100, "change": 1, "prediction": "Buy"}]

@app.get("/health")
def health_check():
    return {"status": "ok"}