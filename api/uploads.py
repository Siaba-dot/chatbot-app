"""Įkeliamų failų įrašymas dalimis su dydžio riba (bendra kelioms API dalims)."""
import os

from fastapi import HTTPException


def save_upload(file, path, max_size):
    """UploadFile -> path; per didelis failas ištrinamas ir grąžinama 413."""
    size = 0
    try:
        with open(path, "wb") as f:
            while chunk := file.file.read(1 << 20):
                size += len(chunk)
                if size > max_size:
                    raise HTTPException(413, "Failas per didelis")
                f.write(chunk)
    except BaseException:
        if os.path.exists(path):
            os.unlink(path)
        raise
    return path
