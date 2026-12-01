from fastapi import FastAPI

app = FastAPI()


@app.get("/health")
def return_health():
    return {"status": "ok"}
