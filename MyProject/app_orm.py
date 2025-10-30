from fastapi import FastAPI, HTTPException, Query, Path, status
from typing import Any, Dict, Optional, List
from sqlalchemy import create_engine, select
from sqlalchemy.orm import declarative_base, mapped_column, Mapped, Session
from sqlalchemy.types import Integer, String, Float, Boolean
import datetime

DATABASE_URL = "sqlite:///lab.db"
engine = create_engine(DATABASE_URL, echo=False, future=True)
Base = declarative_base()

class MediaItem(Base):
    __tablename__ = "media_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    category: Mapped[str] = mapped_column(String, nullable=False)
    duration: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    release_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rating: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "duration": self.duration,
            "release_year": self.release_year,
            "rating": self.rating,
            "created_at": self.created_at,
        }

# Создаём таблицу, если нет
Base.metadata.create_all(engine)

app = FastAPI(title="FastAPI + SQLite (ORM)")


def validate_media_item(data: Dict[str, Any]):
    if not isinstance(data, dict):
        raise HTTPException(400, "Body must be a JSON object")
    if "title" not in data or not isinstance(data["title"], str) or len(data["title"].strip()) < 1:
        raise HTTPException(400, "Invalid or missing 'title'")
    if "category" in data and not isinstance(data["category"], str):
        raise HTTPException(400, "Field 'category' must be a string")
    if "duration" in data and (not isinstance(data["duration"], int) or data["duration"] < 0):
        raise HTTPException(400, "Duration must be a positive integer")
    if "release_year" in data and (
            not isinstance(data["release_year"], int) or data["release_year"] < 1900 or data["release_year"] > 2030):
        raise HTTPException(400, "Release year must be between 1900 and 2030")
    if "rating" in data and (not isinstance(data["rating"], (int, float)) or data["rating"] < 0 or data["rating"] > 10):
        raise HTTPException(400, "Rating must be between 0 and 10")

@app.get("/health", tags=["system"])
def health():
    return {"status": "ok"}

@app.get("/media", tags=["media"])
def list_media(
    q: Optional[str] = Query(None, description="поиск по названию/описанию"),
    category: Optional[str] = Query(None, description="фильтр по категории"),
    min_rating: Optional[float] = Query(None, ge=0, le=10, description="фильтр по рейтингу"),
    sort: Optional[str] = Query(None, description="поле для сортировки"),
    order: Optional[str] = Query("asc", description="порядок сортировки: asc или desc"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    with Session(engine) as session:
        stmt = select(MediaItem)

        if q:
            ql = f"%{q.lower()}%"
            stmt = stmt.where((MediaItem.title.ilike(ql)) | (MediaItem.description.ilike(ql)))
        if category is not None:
            stmt = stmt.where(MediaItem.category == category)
        if min_rating is not None:
            stmt = stmt.where(MediaItem.rating >= min_rating)

        #сортировка
        if sort == "title":
            stmt = stmt.order_by(MediaItem.title.desc() if order == "desc" else MediaItem.title.asc())
        elif sort == "release_year":
            stmt = stmt.order_by(MediaItem.release_year.desc() if order == "desc" else MediaItem.release_year.asc())
        elif sort == "rating":
            stmt = stmt.order_by(MediaItem.rating.desc() if order == "desc" else MediaItem.rating.asc())
        elif sort == "duration":
            stmt = stmt.order_by(MediaItem.duration.desc() if order == "desc" else MediaItem.duration.asc())
        elif sort == "created_at":
            stmt = stmt.order_by(MediaItem.created_at.desc() if order == "desc" else MediaItem.created_at.asc())
        else:
            stmt = stmt.order_by(MediaItem.id.asc())

        stmt = stmt.offset(offset).limit(limit)
        items = session.scalars(stmt).all()

        return [i.to_dict() for i in items]

@app.get("/media/{item_id}", tags=["media"])
def get_media(item_id: int = Path(ge=1)):
    with Session(engine) as session:
        obj = session.get(MediaItem, item_id)
        if not obj:
            raise HTTPException(404, "Media item not found")
        return obj.to_dict()

@app.post("/media", status_code=status.HTTP_201_CREATED, tags=["media"])
def create_media(payload: Dict[str, Any]):
    validate_media_item(payload)

    now = datetime.datetime.now().isoformat()
    obj = MediaItem(
        title=payload["title"].strip(),
        description=payload.get("description"),
        category=payload["category"],
        duration=payload.get("duration"),
        release_year=payload.get("release_year"),
        rating=payload.get("rating"),
        created_at=now,
    )

    with Session(engine) as session:
        session.add(obj)
        session.commit()
        session.refresh(obj)

    return obj.to_dict()

@app.put("/media/{item_id}", tags=["media"])
def update_media(item_id: int, payload: Dict[str, Any]):
    with Session(engine) as session:
        obj = session.get(MediaItem, item_id)
        if not obj:
            raise HTTPException(404, "Media item not found")

        # мердж и валидация
        merged = obj.to_dict() | payload
        validate_media_item(merged)

        obj.title = merged["title"].strip()
        obj.description = merged.get("description")
        obj.category = merged["category"]
        obj.duration = merged.get("duration")
        obj.release_year = merged.get("release_year")
        obj.rating = merged.get("rating")

        session.commit()
        session.refresh(obj)

    return obj.to_dict()

@app.delete("/media/{item_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["media"])
def delete_media(item_id: int = Path(ge=1)):
    with Session(engine) as session:
        obj = session.get(MediaItem, item_id)
        if not obj:
            raise HTTPException(404, "Media item not found")
        session.delete(obj)
        session.commit()

    return None