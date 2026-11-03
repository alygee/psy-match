from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.services.media import media_root

router = APIRouter(prefix="/media", tags=["media"])


@router.get("/psychologists/{name}")
def get_psychologist_photo(name: str) -> FileResponse:
    # Имя — uuid4.hex + .webp; всё остальное (в т.ч. «..») отклоняется.
    stem, _, ext = name.partition(".")
    if ext != "webp" or len(stem) != 32 or not all(c in "0123456789abcdef" for c in stem):
        raise HTTPException(status_code=404)
    path = media_root() / "psychologists" / name
    if not path.is_file():
        raise HTTPException(status_code=404)
    # Имя файла уникально и не меняется, поэтому кэш можно держать долго.
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "public, max-age=31536000, immutable"})
