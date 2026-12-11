from fastapi import FastAPI
from src.api.routes import router
from src.api.claim_routes import router as claims_router


app = FastAPI(
    title="LangChain Chatbot API",
    description="FastAPI chatbot with conversation memory",
    version="1.0.0"
)


app.include_router(
    router,
    prefix="/api/v1",
    tags=["Chatbot"]
)

app.include_router(claims_router, prefix="/api/v1")


@app.get("/")
async def root():

    return {
        "message": "LangChain Chatbot API is running"
    }
