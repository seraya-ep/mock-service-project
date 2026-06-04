from time import time
from typing import Dict

import jwt
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel

SECRET_KEY = "super_secret"
ALGORITHM = "HS256"

app = FastAPI(
    title="Mock User API",
    description="Мок-сервис для регистрации, авторизации и получения данных пользователя по JWT-токену",
    version="1.0.0",
)

# Простое in-memory хранилище. Для мок-сервиса этого достаточно.
# В реальном сервисе здесь была бы база данных.
users: Dict[str, Dict[str, str]] = {}

# Метрики API для Prometheus
REQUEST_COUNT = Counter(
    "api_requests_total",
    "Total number of API requests",
    ["method", "endpoint", "status_code"],
)

RESPONSE_TIME = Histogram(
    "api_response_time_seconds",
    "API response time in seconds",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)


class RegisterRequest(BaseModel):
    username: str
    password: str
    first_name: str
    last_name: str


class LoginRequest(BaseModel):
    username: str
    password: str


def create_token(username: str) -> str:
    payload = {"sub": username, "iat": int(time()), "exp": int(time()) + 3600}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> str:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        return username
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


@app.middleware("http")
async def prometheus_middleware(request: Request, call_next):
    start_time = time()
    route = request.url.path
    status_code = "500"

    try:
        response = await call_next(request)
        status_code = str(response.status_code)
        return response
    finally:
        duration = time() - start_time
        REQUEST_COUNT.labels(
            method=request.method,
            endpoint=route,
            status_code=status_code,
        ).inc()
        RESPONSE_TIME.labels(
            method=request.method,
            endpoint=route,
        ).observe(duration)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/register")
def register(data: RegisterRequest):
    if data.username in users:
        raise HTTPException(status_code=409, detail="User already exists")

    users[data.username] = {
        "password": data.password,
        "first_name": data.first_name,
        "last_name": data.last_name,
    }

    return {"message": "User registered successfully"}


@app.post("/login")
def login(data: LoginRequest):
    user = users.get(data.username)
    if not user or user["password"] != data.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_token(data.username)
    return {"access_token": token, "token_type": "bearer"}


@app.get("/user")
def get_user(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header is required")

    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authorization header must use Bearer token")

    token = authorization.replace("Bearer ", "", 1)
    username = decode_token(token)
    user = users.get(username)

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "username": username,
        "first_name": user["first_name"],
        "last_name": user["last_name"],
    }


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
