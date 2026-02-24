import requests

API_KEY = "2cab30cd35b5c8f59878c0b224e4cb5f"
IMG_BASE = "https://image.tmdb.org/t/p/w500"

def search_movie(query):
    """
    Ищет фильм по любому вводу (UA/EN/RU — как напишешь).
    Возвращает словарь с данными для сохранения и показа:
    title, overview, poster_url, tmdb_url, year, tmdb_id
    """
    # 1) Поиск (язык поиска не критичен)
    url = "https://api.themoviedb.org/3/search/movie"
    params = {
        "api_key": API_KEY,
        "query": query,
        "include_adult": "false",
        "language": "en-US"
    }

    r = requests.get(url, params=params, timeout=15)
    data = r.json()

    if not data.get("results"):
        return None

    first = data["results"][0]
    tmdb_id = first["id"]

    # 2) Детали: сначала пробуем украинский, если пусто — английский
    details_uk = _movie_details(tmdb_id, "uk-UA")
    details_en = _movie_details(tmdb_id, "en-US")

    title = (details_uk.get("title") or "").strip() or (details_en.get("title") or "").strip() or first.get("title")
    overview = (details_uk.get("overview") or "").strip() or (details_en.get("overview") or "").strip() or ""
    release_date = details_uk.get("release_date") or details_en.get("release_date") or first.get("release_date") or ""
    year = release_date[:4] if release_date else None

    poster_path = details_uk.get("poster_path") or details_en.get("poster_path") or first.get("poster_path")
    poster_url = f"{IMG_BASE}{poster_path}" if poster_path else None

    tmdb_url = f"https://www.themoviedb.org/movie/{tmdb_id}"

    return {
        "tmdb_id": tmdb_id,
        "title": title,
        "overview": overview,
        "poster_url": poster_url,
        "tmdb_url": tmdb_url,
        "year": year
    }


def _movie_details(tmdb_id, language):
    url = f"https://api.themoviedb.org/3/movie/{tmdb_id}"
    params = {"api_key": API_KEY, "language": language}
    r = requests.get(url, params=params, timeout=15)
    return r.json() if r.ok else {}