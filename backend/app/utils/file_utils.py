"""
File IO helper utilities.
"""
import os

def save_temp_file(file_data: bytes, filename: str, upload_dir: str = "uploads/") -> str:
    """
    Saves binary stream data to a temporary file locally.
    """
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, filename)
    with open(file_path, "wb") as f:
        f.write(file_data)
    return file_path


def remove_temp_file(file_path: str) -> None:
    """
    Safely deletes a file path if it exists locally.
    """
    if os.path.exists(file_path):
        os.remove(file_path)
