import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "movies.db")


def _try_add_column(cursor, table, column, coltype):
    try:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}")
    except Exception:
        pass


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1) Базовая таблица (на случай "первого запуска")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS movies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            title TEXT,
            watched INTEGER DEFAULT 0
        )
    """)

    # 2) Добавляем нужные колонки, если их ещё нет (безопасно для уже существующей базы)
    _try_add_column(cursor, "movies", "tmdb_id", "INTEGER")
    _try_add_column(cursor, "movies", "tmdb_url", "TEXT")
    _try_add_column(cursor, "movies", "poster_url", "TEXT")
    _try_add_column(cursor, "movies", "overview", "TEXT")
    _try_add_column(cursor, "movies", "year", "TEXT")

    # 3) Чистим дубликаты перед созданием UNIQUE индекса
    # Оставляем запись с минимальным id для каждой пары (user_id, tmdb_id)
    cursor.execute("""
        DELETE FROM movies
        WHERE tmdb_id IS NOT NULL
          AND id NOT IN (
              SELECT MIN(id)
              FROM movies
              WHERE tmdb_id IS NOT NULL
              GROUP BY user_id, tmdb_id
          )
    """)

    # 4) Уникальность: один и тот же пользователь не может добавить один и тот же tmdb_id дважды
    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS uniq_user_tmdb
        ON movies(user_id, tmdb_id)
    """)

    conn.commit()
    conn.close()

def add_movie(user_id, movie) -> bool:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO movies (user_id, title, watched, tmdb_id, tmdb_url, poster_url, overview, year)
            VALUES (?, ?, 1, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                movie["title"],
                movie.get("tmdb_id"),
                movie.get("tmdb_url"),
                movie.get("poster_url"),
                movie.get("overview"),
                movie.get("year"),
            )
        )
        conn.commit()
        return True

    except sqlite3.IntegrityError:
        # Это как раз случай дубля по (user_id, tmdb_id)
        return False

    finally:
        conn.close()

def get_movies(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id, title, tmdb_url FROM movies WHERE user_id = ? ORDER BY id DESC",
        (user_id,)
    )

    movies = cursor.fetchall()
    conn.close()
    return movies


def delete_movie(user_id, movie_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM movies WHERE id = ? AND user_id = ?",
        (movie_id, user_id)
    )

    conn.commit()
    conn.close()


def count_movies(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        "SELECT COUNT(*) FROM movies WHERE user_id = ?",
        (user_id,)
    )

    total = cursor.fetchone()[0]
    conn.close()
    return total

def delete_by_position(user_id: int, position: int) -> bool:
    """
    position = 1..N (как показываем в списке)
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Берём нужную запись по позиции (OFFSET = position-1)
    cursor.execute(
        """
        SELECT id FROM movies
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 1 OFFSET ?
        """,
        (user_id, position - 1)
    )
    row = cursor.fetchone()
    if not row:
        conn.close()
        return False

    movie_id = row[0]

    cursor.execute(
        "DELETE FROM movies WHERE id = ? AND user_id = ?",
        (movie_id, user_id)
    )

    conn.commit()
    conn.close()
    return True