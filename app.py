import uvicorn
import os
from dotenv import load_dotenv

if __name__ == "__main__":
    load_dotenv()
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    
    log_level = os.getenv("LOG_LEVEL", "info").lower()
    uvicorn.run("vae.api.app:create_app", factory=True, host=host, port=port, log_level=log_level)
