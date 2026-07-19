"""
Run script for starting the FastAPI application with uvicorn.
"""
import uvicorn
import os
from dotenv import load_dotenv

load_dotenv()

if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    reload = os.getenv("APP_ENV", "development") == "development"

    print(f"Starting server on {host}:{port} with reload={reload}")
    uvicorn.run("app.main:app", host=host, port=port, reload=reload)
