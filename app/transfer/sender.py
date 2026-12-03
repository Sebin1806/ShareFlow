
import requests
from pathlib import Path
from urllib.parse import quote

from PySide6.QtCore import QThread, Signal

CHUNK_SIZE = 1024 * 1024


class FileSender(QThread):
    progress = Signal(int)
    file_completed = Signal(str)
    transfer_completed = Signal()
    error = Signal(str)

    def __init__(self, ip, files, port=8000):
        super().__init__()

        self.ip = ip
        self.files = files
        self.port = port

    def run(self):
        try:
            base_url = f"http://{self.ip}:{self.port}"

            # Verify that the receiver is running.
            response = requests.get(
                f"{base_url}/health",
                timeout=5
            )
            response.raise_for_status()

            total_size = sum(
                Path(file).stat().st_size
                for file in self.files
            )

            sent_size = 0

            for file_path in self.files:
                path = Path(file_path)
                file_size = path.stat().st_size
                current_file_sent = 0

                def file_chunks():
                    nonlocal current_file_sent

                    with path.open("rb") as file:
                        while True:
                            chunk = file.read(CHUNK_SIZE)

                            if not chunk:
                                break

                            current_file_sent += len(chunk)
                            self.progress.emit(
                                int(
                                    (sent_size + current_file_sent)
                                    / max(total_size, 1) * 100
                                )
                            )

                            yield chunk

                response = requests.put(
                    f"{base_url}/upload",
                    params={"filename": path.name},
                    data=file_chunks(),
                    headers={
                        "Content-Type": "application/octet-stream",
                        "Content-Length": str(file_size)
                    },
                    timeout=(10, None)
                )

                response.raise_for_status()

                sent_size += file_size
                self.file_completed.emit(path.name)

            self.progress.emit(100)
            self.transfer_completed.emit()

        except Exception as e:
            self.error.emit(str(e))
