
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes.auth import router as auth_router
from routes.documents import router as documents_router
from routes.chats import router as chats_router


@asynccontextmanager
async def lifespan(app: FastAPI):

    print("\n========== KNOWA STARTING ==========\n")

    from services.embedding_service import model, tokenizer

    app.state.embedding_model = model
    app.state.embedding_tokenizer = tokenizer

    print("\nE5 (multilingual-e5-small) is ready!")
    print("\n========== KNOWA READY ==========\n")

    yield

    print("\nKNOWA backend shutting down...")


app = FastAPI(
    title="KNOWA",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register API routers
app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(chats_router)


@app.get("/")
def home():
    return {"message": "Welcome to KNOWA!"}
