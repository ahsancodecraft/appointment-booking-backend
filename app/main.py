from fastapi import FastAPI

from app.api import appointments, auth, availability

app = FastAPI(title="Appointment Booking API", version="1.0.0")

app.include_router(auth.router, prefix="/api/v1")
app.include_router(availability.router, prefix="/api/v1")
app.include_router(appointments.router, prefix="/api/v1")


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
