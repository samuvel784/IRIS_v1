import ast
import json
import operator
import os
import urllib.parse
import urllib.request
import hashlib
import base64
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional


_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _safe_eval(node):
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError("unsupported constant")
    if isinstance(node, ast.BinOp):
        op = _SAFE_OPS.get(type(node.op))
        if op is None:
            raise ValueError("unsupported operator")
        return op(_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp):
        op = _SAFE_OPS.get(type(node.op))
        if op is None:
            raise ValueError("unsupported operator")
        return op(_safe_eval(node.operand))
    raise ValueError("unsupported expression")


USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


def _fetch(url: str, timeout: int = 15) -> Optional[str]:
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return None
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception:
        return None


def _fetch_json(url: str, timeout: int = 15) -> Optional[dict]:
    raw = _fetch(url, timeout)
    if raw:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None
    return None


def search_web(query: str) -> dict:
    encoded = urllib.parse.quote(query)
    html = _fetch(f"https://html.duckduckgo.com/html/?q={encoded}")
    if not html:
        return {"error": "Failed to search"}
    import re
    results = []
    for match in re.finditer(r'<a rel="nofollow" class="result__a" href="(.*?)">.*?<b>(.*?)</b>.*?<a class="result__snippet".*?>(.*?)</a>', html, re.DOTALL):
        url = match.group(1)
        title = re.sub(r"<[^>]+>", "", match.group(2)).strip()
        snippet = re.sub(r"<[^>]+>", "", match.group(3)).strip()
        results.append({"title": title, "url": url, "snippet": snippet})
        if len(results) >= 5:
            break
    return {"results": results, "count": len(results)}


def read_url(url: str) -> dict:
    html = _fetch(url)
    if not html:
        return {"error": "Failed to fetch URL"}
    import re
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text).strip()[:5000]
    return {"content": text, "url": url, "length": len(text)}


def _load_default_timezone() -> str | None:
    try:
        path = Path(__file__).resolve().parent.parent / "config" / "api_keys.json"
        if path.exists():
            cfg = json.loads(path.read_text(encoding="utf-8"))
            return cfg.get("timezone")
    except Exception:
        pass
    return None


def get_current_time(timezone_name: Optional[str] = None) -> dict:
    if not timezone_name:
        timezone_name = _load_default_timezone()
    try:
        import zoneinfo
        if timezone_name and timezone_name in zoneinfo.available_timezones():
            tz = zoneinfo.ZoneInfo(timezone_name)
            now = datetime.now(tz)
            return {"time": now.strftime("%I:%M:%S %p"), "date": now.strftime("%A, %B %d, %Y"), "timezone": timezone_name, "utc_offset": now.strftime("%z")}
    except (ImportError, KeyError):
        pass
    now = datetime.now(timezone.utc)
    return {"time": now.strftime("%I:%M:%S %p"), "date": now.strftime("%A, %B %d, %Y"), "timezone": "UTC", "utc_offset": "+0000"}


def get_weather(location: str) -> dict:
    data = _fetch_json(f"https://wttr.in/{urllib.parse.quote(location)}?format=j1")
    if not data or "current_condition" not in data:
        return {"error": f"Weather data unavailable for '{location}'"}
    cc = data["current_condition"][0]
    return {
        "location": data.get("nearest_area", [{}])[0].get("areaName", [{}])[0].get("value", location),
        "temperature": f"{cc.get('temp_C', '?')}degC / {cc.get('temp_F', '?')}degF",
        "condition": cc.get("weatherDesc", [{}])[0].get("value", "Unknown"),
        "humidity": f"{cc.get('humidity', '?')}%",
        "wind": f"{cc.get('windspeedKmph', '?')} km/h",
        "feels_like": f"{cc.get('FeelsLikeC', '?')}degC",
    }


def get_news(category: str = "top") -> dict:
    api_key = os.environ.get("NEWS_API_KEY", "")
    articles = []
    if api_key:
        data = _fetch_json(f"https://newsapi.org/v2/top-headlines?country=us&category={urllib.parse.quote(category)}&pageSize=5&apiKey={api_key}")
        if data and data.get("status") == "ok":
            for a in data.get("articles", []):
                articles.append({"title": a.get("title", ""), "source": a.get("source", {}).get("name", ""), "url": a.get("url", "")})
            return {"articles": articles, "category": category}
    return search_news_rss(category)


def generate_image(prompt: str) -> dict:
    encoded = urllib.parse.quote(prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&nologo=true"
    return {"prompt": prompt, "image_url": url, "note": "Image may take a moment to generate. Open the URL in a browser."}


def _detect_text_language(text: str) -> str:
    try:
        from langdetect import detect_langs, DetectorFactory, LangDetectException
        DetectorFactory.seed = 0
        if len(text.strip()) < 5:
            return ""
        probs = detect_langs(text.strip())
        if probs:
            return probs[0].lang
    except (LangDetectException, ImportError):
        pass
    return ""


def translate_text(text: str, target_language: str = "es") -> dict:
    source = _detect_text_language(text)
    langpair = f"{source}|{urllib.parse.quote(target_language)}" if source else f"|{urllib.parse.quote(target_language)}"
    data = _fetch_json(f"https://api.mymemory.translated.net/get?q={urllib.parse.quote(text)}&langpair={langpair}")
    if not data:
        return {"error": "Translation failed"}
    translated = data.get("responseData", {}).get("translatedText", "")
    detected_source = source or data.get("responseData", {}).get("detectedLanguage", "")
    return {
        "original": text,
        "translated": translated,
        "source_language": detected_source or "unknown",
        "target_language": target_language,
    }


def calculate(expression: str) -> dict:
    safe = expression.replace("^", "**")
    try:
        tree = ast.parse(safe, mode="eval")
        result = _safe_eval(tree)
        return {"expression": expression, "result": result}
    except Exception:
        return {"error": "Invalid expression"}


def get_definition(word: str) -> dict:
    data = _fetch_json(f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(word)}")
    if not data or isinstance(data, dict):
        return {"error": f"No definition found for '{word}'"}
    entry = data[0]
    meanings = []
    for m in entry.get("meanings", []):
        defs = [d.get("definition", "") for d in m.get("definitions", [])[:2]]
        meanings.append({"part_of_speech": m.get("partOfSpeech", ""), "definitions": defs})
    return {"word": word, "phonetic": entry.get("phonetic", ""), "meanings": meanings}


def get_joke() -> dict:
    data = _fetch_json("https://v2.jokeapi.dev/joke/Any?type=twopart&safe-mode")
    if data and data.get("type") == "twopart":
        return {"setup": data.get("setup", ""), "delivery": data.get("delivery", "")}
    data2 = _fetch_json("https://v2.jokeapi.dev/joke/Any?type=single&safe-mode")
    if data2 and data2.get("joke"):
        return {"joke": data2["joke"]}
    return {"error": "No joke found"}


def get_quote() -> dict:
    data = _fetch_json("https://api.quotable.io/random")
    if data:
        return {"quote": data.get("content", ""), "author": data.get("author", "Unknown")}
    return {"error": "No quote found"}


def convert_units(value: float, from_unit: str, to_unit: str) -> dict:
    conversions = {
        ("celsius", "fahrenheit"): lambda v: v * 9/5 + 32,
        ("fahrenheit", "celsius"): lambda v: (v - 32) * 5/9,
        ("kg", "lb"): lambda v: v * 2.20462,
        ("lb", "kg"): lambda v: v / 2.20462,
        ("km", "miles"): lambda v: v * 0.621371,
        ("miles", "km"): lambda v: v / 0.621371,
        ("meter", "ft"): lambda v: v * 3.28084,
        ("ft", "meter"): lambda v: v / 3.28084,
        ("liter", "gallon"): lambda v: v * 0.264172,
        ("gallon", "liter"): lambda v: v / 0.264172,
    }
    key = (from_unit.lower(), to_unit.lower())
    if key in conversions:
        result = conversions[key](value)
        return {"value": value, "from": from_unit, "to": to_unit, "result": round(result, 4)}
    return {"error": f"Conversion from {from_unit} to {to_unit} not supported"}


def encode_decode(text: str, action: str = "base64_encode") -> dict:
    try:
        if action == "base64_encode":
            result = base64.b64encode(text.encode()).decode()
        elif action == "base64_decode":
            result = base64.b64decode(text).decode()
        elif action == "md5":
            result = hashlib.md5(text.encode()).hexdigest()
        elif action == "sha256":
            result = hashlib.sha256(text.encode()).hexdigest()
        elif action == "url_encode":
            result = urllib.parse.quote(text)
        elif action == "url_decode":
            result = urllib.parse.unquote(text)
        else:
            return {"error": f"Unknown action: {action}"}
        return {"action": action, "input": text[:100], "result": result[:200]}
    except Exception:
        return {"error": "Encoding/decoding failed"}


def generate_password(length: int = 16) -> dict:
    import secrets
    import string
    chars = string.ascii_letters + string.digits + "!@#$%^&*"
    length = max(8, min(64, length))
    password = "".join(secrets.choice(chars) for _ in range(length))
    return {"password": password, "length": length}


def shorten_url(url: str) -> dict:
    short = _fetch(f"https://tinyurl.com/api-create.php?url={urllib.parse.quote(url)}")
    if short and short.startswith("http"):
        return {"original": url, "short": short.strip()}
    return {"short": url, "note": "URL shortening unavailable, returned original"}


def get_ip_info() -> dict:
    data = _fetch_json("https://ipapi.co/json/")
    if data:
        return {
            "ip": data.get("ip", ""), "city": data.get("city", ""),
            "region": data.get("region", ""), "country": data.get("country_name", ""),
            "isp": data.get("org", ""), "latitude": data.get("latitude"), "longitude": data.get("longitude"),
        }
    return {"error": "Could not get IP info"}


def get_crypto_price(coin: str = "bitcoin", currency: str = "usd") -> dict:
    data = _fetch_json(f"https://api.coingecko.com/api/v3/simple/price?ids={urllib.parse.quote(coin.lower())}&vs_currencies={urllib.parse.quote(currency.lower())}")
    coin_key = coin.lower()
    if data and coin_key in data:
        price = data[coin_key].get(currency.lower(), "N/A")
        return {"coin": coin, "currency": currency.upper(), "price": price}
    return {"error": f"Could not get price for {coin}"}


def get_exchange_rate(base: str = "USD", target: str = "EUR") -> dict:
    data = _fetch_json(f"https://api.exchangerate-api.com/v4/latest/{urllib.parse.quote(base.upper())}")
    if data and target.upper() in data.get("rates", {}):
        rate = data["rates"][target.upper()]
        return {"base": base.upper(), "target": target.upper(), "rate": rate, "updated": data.get("date", "")}
    return {"error": f"Could not get exchange rate for {base}/{target}"}


def search_youtube_api(query: str) -> dict:
    html = _fetch(f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}&hl=en")
    if not html:
        return {"error": "YouTube search failed"}
    import re
    import json as _json
    videos = []
    try:
        data_match = re.search(r"var ytInitialData = ({.*?});", html, re.DOTALL)
        if data_match:
            data = _json.loads(data_match.group(1))
            contents = data.get("contents", {}).get("twoColumnSearchResultsRenderer", {}).get("primaryContents", {}).get("sectionListRenderer", {}).get("contents", [])
            for section in contents:
                items = section.get("itemSectionRenderer", {}).get("contents", [])
                for item in items:
                    vr = item.get("videoRenderer", {})
                    if vr:
                        title_runs = vr.get("title", {}).get("runs", [])
                        title = "".join(r.get("text", "") for r in title_runs)
                        videos.append({"title": title, "videoId": vr.get("videoId", ""), "views": vr.get("viewCountText", {}).get("simpleText", "")})
                        if len(videos) >= 5: break
                if len(videos) >= 5: break
    except Exception:
        pass
    if not videos:
        return {"query": query, "results": [{"title": t.strip()} for t in re.findall(r'<title>(.*?)</title>', html)[:3]]}
    return {"query": query, "results": videos}


def get_country_info(country: str) -> dict:
    data = _fetch_json(f"https://restcountries.com/v3.1/name/{urllib.parse.quote(country)}")
    if not data or isinstance(data, dict):
        return {"error": f"No info for '{country}'"}
    c = data[0]
    return {
        "name": c.get("name", {}).get("common", ""), "capital": ", ".join(c.get("capital", [])),
        "region": c.get("region", ""), "population": f"{c.get('population', 0):,}",
        "languages": ", ".join(c.get("languages", {}).values()),
        "currency": ", ".join(f"{v.get('name', '')} ({v.get('symbol', '')})" for v in c.get("currencies", {}).values()),
        "flag": c.get("flags", {}).get("png", ""),
    }


def get_random_user() -> dict:
    data = _fetch_json("https://randomuser.me/api/")
    if data and data.get("results"):
        u = data["results"][0]
        return {"name": f"{u.get('name', {}).get('first', '')} {u.get('name', {}).get('last', '')}", "gender": u.get("gender", ""), "email": u.get("email", ""), "country": u.get("location", {}).get("country", ""), "picture": u.get("picture", {}).get("thumbnail", "")}
    return {"error": "Could not fetch user"}


def get_dog_image() -> dict:
    data = _fetch_json("https://dog.ceo/api/breeds/image/random")
    if data and data.get("status") == "success":
        return {"image_url": data["message"]}
    return {"error": "Could not fetch dog image"}


def get_astronomy_picture() -> dict:
    api_key = os.environ.get("NASA_API_KEY", "DEMO_KEY")
    data = _fetch_json(f"https://api.nasa.gov/planetary/apod?api_key={api_key}")
    if data:
        if data.get("error"):
            return {"error": f"NASA API: {data['error'].get('message', 'rate limited')}"}
        return {"title": data.get("title", ""), "explanation": data.get("explanation", "")[:500], "image_url": data.get("url", ""), "date": data.get("date", "")}
    return {"error": "Could not fetch APOD"}


def search_wikipedia(query: str) -> dict:
    data = _fetch_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(query)}")
    if data and "title" in data and "extract" in data:
        return {"title": data["title"], "extract": data["extract"][:1500], "url": data.get("content_urls", {}).get("desktop", {}).get("page", "")}
    return {"error": f"No Wikipedia results for '{query}'"}


def get_recipe() -> dict:
    data = _fetch_json("https://www.themealdb.com/api/json/v1/1/random.php")
    if data and data.get("meals"):
        meal = data["meals"][0]
        ingredients = []
        for i in range(1, 21):
            ing = meal.get(f"strIngredient{i}")
            meas = meal.get(f"strMeasure{i}")
            if ing and ing.strip():
                ingredients.append(f"{meas} {ing}".strip())
        return {"name": meal.get("strMeal", ""), "category": meal.get("strCategory", ""), "area": meal.get("strArea", ""), "ingredients": ingredients, "instructions": meal.get("strInstructions", "")[:1000], "image": meal.get("strMealThumb", "")}
    return {"error": "Could not fetch recipe"}


def search_movies(title: str) -> dict:
    api_key = os.environ.get("OMDB_API_KEY", "")
    if not api_key:
        return {"error": "OMDB API key not set. Set OMDB_API_KEY in .env"}
    data = _fetch_json(f"https://www.omdbapi.com/?t={urllib.parse.quote(title)}&apikey={api_key}")
    if data and data.get("Response") == "True":
        return {"title": data.get("Title", ""), "year": data.get("Year", ""), "rated": data.get("Rated", ""), "genre": data.get("Genre", ""), "plot": data.get("Plot", "")[:500], "imdb_rating": data.get("imdbRating", ""), "poster": data.get("Poster", "")}
    return {"error": f"No movie info found for '{title}'"}


def get_music_lyrics(artist: str, title: str) -> dict:
    data = _fetch_json(f"https://api.lyrics.ovh/v1/{urllib.parse.quote(artist)}/{urllib.parse.quote(title)}")
    if data and "lyrics" in data:
        return {"artist": artist, "title": title, "lyrics": data["lyrics"][:2000]}
    return {"error": f"No lyrics found for {artist} - {title}"}


def get_random_fact() -> dict:
    data = _fetch_json("https://uselessfacts.jsph.pl/api/v2/facts/random?language=en")
    if data and "text" in data:
        return {"fact": data["text"]}
    return {"error": "No fact found"}


def get_quiz_question() -> dict:
    data = _fetch_json("https://opentdb.com/api.php?amount=1&type=multiple")
    if data and data.get("results"):
        q = data["results"][0]
        options = q.get("incorrect_answers", []) + [q.get("correct_answer", "")]
        import random
        random.shuffle(options)
        return {"category": q.get("category", ""), "difficulty": q.get("difficulty", ""), "question": q.get("question", ""), "options": options, "answer": q.get("correct_answer", "")}
    return {"error": "No quiz question found"}


def get_holidays(country: str = "US", year: Optional[int] = None) -> dict:
    import datetime
    y = year or datetime.datetime.now().year
    data = _fetch_json(f"https://date.nager.at/api/v3/publicholidays/{y}/{urllib.parse.quote(country.upper())}")
    if data and isinstance(data, list):
        holidays = [{"date": h.get("date", ""), "name": h.get("localName", h.get("name", "")), "fixed": h.get("fixed", False)} for h in data[:15]]
        return {"country": country.upper(), "year": y, "holidays": holidays}
    return {"error": f"No holidays found for {country}"}


def get_github_trending(language: str = "", since: str = "daily") -> dict:
    lang_part = f"/{urllib.parse.quote(language)}" if language else ""
    html = _fetch(f"https://github.com/trending{lang_part}?since={since}")
    if not html:
        return {"error": "Could not fetch trending repos"}
    import re
    repos = []
    for match in re.finditer(r'href="/([^/"]+/[^/"]+)"[^>]*>.*?<p class="col-9 color-fg-muted my-1 pr-4">(.*?)</p>', html, re.DOTALL):
        repos.append({"repo": match.group(1), "description": re.sub(r"<[^>]+>", "", match.group(2)).strip()})
        if len(repos) >= 10:
            break
    return {"repos": repos}


def search_academic_papers(query: str) -> dict:
    data = _fetch_json(f"http://export.arxiv.org/api/query?search_query=all:{urllib.parse.quote(query)}&start=0&max_results=5")
    if data:
        import re
        papers = []
        for entry in re.findall(r"<entry>(.*?)</entry>", data, re.DOTALL):
            title = re.search(r"<title>(.*?)</title>", entry)
            authors = re.findall(r"<name>(.*?)</name>", entry)
            summary = re.search(r"<summary>(.*?)</summary>", entry, re.DOTALL)
            papers.append({"title": (title.group(1) if title else "").strip(), "authors": authors[:3], "summary": (summary.group(1)[:300] if summary else "").strip()})
        return {"query": query, "results": papers}
    return {"error": "No papers found"}


def get_stock_price(symbol: str) -> dict:
    html = _fetch(f"https://finance.yahoo.com/quote/{urllib.parse.quote(symbol.upper())}")
    if not html:
        return {"error": f"Could not fetch price for {symbol}"}
    import re
    price = re.search(r'data-symbol="' + re.escape(symbol.upper()) + r'"[^>]*data-field="regularMarketPrice"[^>]*value="([^"]+)"', html)
    change = re.search(r'data-symbol="' + re.escape(symbol.upper()) + r'"[^>]*data-field="regularMarketChange"[^>]*value="([^"]+)"', html)
    if price:
        return {"symbol": symbol.upper(), "price": price.group(1), "change": change.group(1) if change else "N/A"}
    return {"error": f"Could not parse price for {symbol}"}


def search_news_rss(topic: str = "top stories") -> dict:
    query = topic if topic != "top stories" else ""
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=en-US&gl=US&ceid=US:en" if query else "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en"
    xml = _fetch(url)
    if not xml:
        return {"error": "News RSS unavailable"}
    import re
    articles = []
    for item in re.findall(r"<item>(.*?)</item>", xml, re.DOTALL):
        title = re.search(r"<title>(.*?)</title>", item)
        link = re.search(r"<link>(.*?)</link>", item)
        if title:
            articles.append({"title": title.group(1).strip(), "url": link.group(1).strip() if link else ""})
        if len(articles) >= 8:
            break
    return {"articles": articles, "source": "Google News RSS"}
