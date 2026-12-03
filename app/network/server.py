
import threading
import uuid
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request

app = FastAPI(title="ShareFlow Receiver")


def set_save_directory(folder):
    global SAVE_DIRECTORY
    SAVE_DIRECTORY = Path(folder).resolve()
    SAVE_DIRECTORY.mkdir(parents=True, exist_ok=True)

    
SAVE_DIRECTORY = Path("received").resolve()
CHUNK_SIZE = 1024 * 1024  # 1 MB


def unique_path(filename: str) -> Path:
    # Prevent directory traversal and unsafe Windows filenames.
    filename = Path(filename).name
    filename = "".join(
        c for c in filename
        if c.isalnum() or c in " ._-()"
    ).strip(" .")

    if not filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    # Avoid Windows reserved device names.
    stem = filename.split(".")[0].upper()
    reserved = {
        "CON", "PRN", "AUX", "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10))
    }

    if stem in reserved:
        filename = "_" + filename

    destination = SAVE_DIRECTORY / filename

    counter = 1
    while destination.exists():
        original = Path(filename)
        destination = SAVE_DIRECTORY / (
            f"{original.stem} ({counter}){original.suffix}"
        )
        counter += 1

    return destination


@app.get("/health")
async def health():
    return {"status": "online", "application": "ShareFlow"}


@app.put("/upload")
async def upload_file(
    request: Request,
    filename: str = Query(...)
):
    SAVE_DIRECTORY.mkdir(parents=True, exist_ok=True)

    destination = unique_path(filename)
    temp_path = destination.with_name(
        destination.name + "." + uuid.uuid4().hex + ".part"
    )

    try:
        with temp_path.open("wb") as file:
            async for chunk in request.stream():
                if chunk:
                    file.write(chunk)

        temp_path.replace(destination)

        return {
            "status": "success",
            "filename": destination.name,
            "message": "File received successfully"
        }

    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


class FileServer:
    def __init__(self, host="0.0.0.0", port=8000):
        self.host = host
        self.port = port
        self.server = None
        self.thread = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return

        config = uvicorn.Config(
            app,
            host=self.host,
            port=self.port,
            log_level="error"
        )

        self.server = uvicorn.Server(config)

        self.thread = threading.Thread(
            target=self.server.run,
            daemon=True
        )

        self.thread.start()

    def stop(self):
        if self.server:
            self.server.should_exit = True

        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=3)

        self.server = None
        self.thread = None
