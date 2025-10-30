from fastapi import FastAPI, HTTPException, Query, Path, status
from typing import Any, Dict, Optional, List
import sqlite3
import datetime

DB_PATH = "lab.db"

app = FastAPI(title="FastAPI + SQLite (raw)")

# Инициализация БД
with sqlite3.connect(DB_PATH) as conn:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS media_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            category TEXT NOT NULL,
            duration INTEGER,
            release_year INTEGER,
            rating REAL,
            created_at TEXT
        );
        """
    )

def row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row[0],
        "title": row[1],
        "description": row[2],
        "category": row[3],
        "duration": row[4],
        "release_year": row[5],
        "rating": row[6],
        "created_at": row[8],
    }

def validate_media_item(data: Dict[str, Any]):
    if not isinstance(data, dict):
        raise HTTPException(400, "Body must be a JSON object")
    if "title" not in data or not isinstance(data["title"], str) or len(data["title"].strip()) < 1:
        raise HTTPException(400, "Invalid or missing 'title'")
    if "duration" in data and (not isinstance(data["duration"], int) or data["duration"] < 0):
        raise HTTPException(400, "Duration must be a positive integer")
    if "release_year" in data and (not isinstance(data["release_year"], int) or data["release_year"] < 1900 or data["release_year"] > 2030):
        raise HTTPException(400, "Release year must be between 1900 and 2030")
    if "rating" in data and (not isinstance(data["rating"], (int, float)) or data["rating"] < 0 or data["rating"] > 10):
        raise HTTPException(400, "Rating must be between 0 and 10")
    if "category" in data and not isinstance(data["category"], str):
        raise HTTPException(400, "Field 'category' must be a string")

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
    sql = "SELECT id,title,description,category,duration,release_year,rating,created_at FROM media_items WHERE 1=1"
    params: List[Any] = []

    if q:
        sql += " AND (LOWER(title) LIKE ? OR LOWER(description) LIKE ?)"
        like = f"%{q.lower()}%"
        params.extend([like, like])

    if category is not None:
        sql += " AND category = ?"
        params.append(category)

    if min_rating is not None:
        sql += " AND rating >= ?"
        params.append(min_rating)

    #сортировка
    if sort in ["title", "release_year", "rating", "duration", "created_at"]:
        order_dir = "DESC" if order and order.lower() == "desc" else "ASC"
        sql += f" ORDER BY {sort} {order_dir}"
    else:
        sql += " ORDER BY id ASC"

    sql += " LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(sql, params)
        rows = cur.fetchall()

    return [row_to_dict(r) for r in rows]

@app.get("/media/{item_id}", tags=["media"])
def get_media(item_id: int = Path(ge=1)):
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT id,title,description,category,duration,release_year,rating,created_at FROM media_items WHERE id = ?",
            (item_id,),
        )
        row = cur.fetchone()

    if not row:
        raise HTTPException(404, "Media item not found")
    return row_to_dict(row)

@app.post("/media", status_code=status.HTTP_201_CREATED, tags=["media"])
def create_media(payload: Dict[str, Any]):
    validate_media_item(payload)

    title = payload["title"].strip()
    category = payload["category"]
    description = payload.get("description")
    duration = payload.get("duration")
    release_year = payload.get("release_year")
    rating = payload.get("rating")
    created_at = datetime.datetime.now().isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "INSERT INTO media_items (title,description,category,duration,release_year,rating,created_at) VALUES (?,?,?,?,?,?,?,?)",
            (title, description, category, duration, release_year, rating, created_at),
        )
        item_id = cur.lastrowid
        conn.commit()

    return get_media(item_id)

@app.put("/media/{item_id}", tags=["media"])
def update_media(item_id: int, payload: Dict[str, Any]):
    # читаем текущий
    existing = get_media(item_id)
    # мердж без сложностей
    merged = {**existing, **payload}

    # валидация обязательных
    validate_media_item(merged)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE media_items SET title=?, description=?, category=?, duration=?, release_year=?, rating=? WHERE id=?",
            (
                merged["title"].strip(),
                merged.get("description"),
                merged["category"],
                merged.get("duration"),
                merged.get("release_year"),
                merged.get("rating"),
                item_id,
            ),
        )
        conn.commit()

    return get_media(item_id)

@app.delete("/media/{item_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["media"])
def delete_media(item_id: int = Path(ge=1)):
    # проверим, что есть
    _ = get_media(item_id)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM media_items WHERE id=?", (item_id,))
        conn.commit()

    return None