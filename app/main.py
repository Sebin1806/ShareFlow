from app.network.server import FileServer, set_save_directory
import socket
import sys
from pathlib import Path

import requests

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QListWidget,
    QFileDialog,
    QProgressBar,
    QMessageBox
)

from PySide6.QtCore import Qt

from app.network.server import FileServer
from app.transfer.sender import FileSender


PORT = 8000


def get_local_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        # Finds the preferred local network interface.
        sock.connect(("192.0.2.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


class ShareFlow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("ShareFlow - File Sharing")
        self.resize(650, 570)

        self.server = FileServer(port=PORT)
        self.sender = None
        self.selected_files = []

        self.receive_directory = Path("received").resolve()
        self.receive_directory.mkdir(
            parents=True,
            exist_ok=True
        )

        self.local_ip = get_local_ip()

        self.setup_ui()

    def setup_ui(self):

        central = QWidget()
        self.setCentralWidget(central)

        layout = QVBoxLayout(central)
        layout.setSpacing(12)
        layout.setContentsMargins(25, 25, 25, 25)

        title = QLabel("ShareFlow")
        title.setStyleSheet(
            "font-size: 28px; font-weight: bold;"
        )

        subtitle = QLabel(
            "Simple and fast file sharing over your local network"
        )

        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Device information
        device_label = QLabel("YOUR DEVICE")
        device_label.setStyleSheet(
            "font-weight: bold; margin-top: 10px;"
        )

        self.ip_label = QLabel(
            f"IP Address: {self.local_ip}:{PORT}"
        )

        self.server_status = QLabel(
            "Receiver Status: Stopped"
        )

        self.start_button = QPushButton(
            "Start Receiving"
        )

        self.start_button.clicked.connect(
            self.toggle_server
        )

        layout.addWidget(device_label)
        layout.addWidget(self.ip_label)
        layout.addWidget(self.server_status)
        layout.addWidget(self.start_button)

        # Receive directory
        self.folder_label = QLabel(
            f"Save Location: {self.receive_directory}"
        )

        folder_button = QPushButton(
            "Change Receive Folder"
        )

        folder_button.clicked.connect(
            self.change_folder
        )

        layout.addWidget(self.folder_label)
        layout.addWidget(folder_button)

        # Destination IP
        destination_label = QLabel(
            "DESTINATION DEVICE"
        )

        self.ip_input = QLineEdit()
        self.ip_input.setPlaceholderText(
            "Enter receiver IP address (example: 192.168.1.10)"
        )

        layout.addWidget(destination_label)
        layout.addWidget(self.ip_input)

        # File selection
        file_label = QLabel("SELECT FILES")

        self.file_list = QListWidget()

        select_button = QPushButton(
            "Select Files"
        )

        select_button.clicked.connect(
            self.select_files
        )

        clear_button = QPushButton(
            "Clear Files"
        )

        clear_button.clicked.connect(
            self.clear_files
        )

        file_buttons = QHBoxLayout()
        file_buttons.addWidget(select_button)
        file_buttons.addWidget(clear_button)

        layout.addWidget(file_label)
        layout.addWidget(self.file_list)
        layout.addLayout(file_buttons)

        # Send
        self.send_button = QPushButton(
            "Send Files"
        )

        self.send_button.setStyleSheet(
            """
            QPushButton {
                background-color: #2563eb;
                color: white;
                padding: 12px;
                font-weight: bold;
                border-radius: 6px;
            }
            QPushButton:disabled {
                background-color: #888888;
            }
            """
        )

        self.send_button.clicked.connect(
            self.send_files
        )

        layout.addWidget(self.send_button)

        # Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)

        self.status_label = QLabel(
            "Status: Ready"
        )

        layout.addWidget(self.progress_bar)
        layout.addWidget(self.status_label)

        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #f5f6fa;
                color: #222222;
                font-size: 13px;
            }

            QPushButton {
                padding: 8px;
                border: 1px solid #cccccc;
                border-radius: 5px;
                background-color: white;
            }

            QLineEdit, QListWidget {
                background-color: white;
                border: 1px solid #cccccc;
                border-radius: 5px;
                padding: 8px;
            }
            """
        )

    def toggle_server(self):

        if self.sender and self.sender.isRunning():
            QMessageBox.warning(
                self,
                "Transfer in progress",
                "Wait for the current transfer to finish."
            )
            return

        if self.server.thread and self.server.thread.is_alive():
            self.server.stop()

            self.server_status.setText(
                "Receiver Status: Stopped"
            )

            self.start_button.setText(
                "Start Receiving"
            )

        else:
            self.server.start()

            self.server_status.setText(
                "Receiver Status: Running"
            )

            self.start_button.setText(
                "Stop Receiving"
            )

            self.status_label.setText(
                f"Listening on {self.local_ip}:{PORT}"
            )

    def change_folder(self):

        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Receive Folder",
            str(self.receive_directory)
        )

        if folder:
            self.receive_directory = Path(folder).resolve()
            set_save_directory(self.receive_directory)

            self.folder_label.setText(
                f"Save Location: {self.receive_directory}"
            )

    def select_files(self):

        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Files to Send"
        )

        for file in files:
            if file not in self.selected_files:
                self.selected_files.append(file)
                self.file_list.addItem(
                    Path(file).name
                )

    def clear_files(self):

        self.selected_files.clear()
        self.file_list.clear()
        self.progress_bar.setValue(0)

    def send_files(self):

        ip = self.ip_input.text().strip()

        if not ip:
            QMessageBox.warning(
                self,
                "Missing IP",
                "Enter the receiver's IP address."
            )
            return

        try:
            socket.inet_aton(ip)
        except OSError:
            QMessageBox.warning(
                self,
                "Invalid IP",
                "Enter a valid IPv4 address."
            )
            return

        if not self.selected_files:
            QMessageBox.warning(
                self,
                "No Files",
                "Select at least one file."
            )
            return

        if self.sender and self.sender.isRunning():
            return

        self.progress_bar.setValue(0)
        self.send_button.setEnabled(False)

        self.status_label.setText(
            "Connecting to receiver..."
        )

        self.sender = FileSender(
            ip,
            self.selected_files,
            PORT
        )

        self.sender.progress.connect(
            self.progress_bar.setValue
        )

        self.sender.file_completed.connect(
            self.on_file_completed
        )

        self.sender.transfer_completed.connect(
            self.on_transfer_completed
        )

        self.sender.error.connect(
            self.on_transfer_error
        )

        self.sender.start()

    def on_file_completed(self, filename):

        self.status_label.setText(
            f"Sent: {filename}"
        )

    def on_transfer_completed(self):

        self.send_button.setEnabled(True)

        self.status_label.setText(
            "Status: All files transferred successfully!"
        )

        QMessageBox.information(
            self,
            "Transfer Complete",
            "All files were sent successfully."
        )

    def on_transfer_error(self, message):

        self.send_button.setEnabled(True)

        self.status_label.setText(
            "Status: Transfer failed"
        )

        QMessageBox.critical(
            self,
            "Transfer Error",
            message
        )

    def closeEvent(self, event):

        if self.sender and self.sender.isRunning():
            QMessageBox.warning(
                self,
                "Transfer in progress",
                "Wait for the transfer to finish before closing."
            )
            event.ignore()
            return

        self.server.stop()
        event.accept()


if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = ShareFlow()
    window.show()

    sys.exit(app.exec())
