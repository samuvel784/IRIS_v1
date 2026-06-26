import urllib.request
import urllib.error
import urllib.parse


def weather_action(parameters: dict, player=None, session_memory=None):
    city = parameters.get("city", "").strip()
    if not city:
        return "Boss, please provide a city name for the weather report."

    try:
        url = f"https://wttr.in/{urllib.parse.quote(city)}?format=%C+%t+%w+%h&lang=en"
        req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
        raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8").strip()

        if not raw or "Unknown location" in raw:
            return f"Boss, I couldn't find weather data for {city}."

        parts = raw.split()
        condition = parts[0] if parts else "Unknown"
        temp = parts[1] if len(parts) > 1 else ""
        wind = parts[2] if len(parts) > 2 else ""
        humidity = parts[3] if len(parts) > 3 else ""

        summary = f"Weather in {city}: {condition}, {temp}, wind {wind}, humidity {humidity}."
        if player:
            player.write_log(f"IRIS: {summary}")
        return summary

    except urllib.error.URLError:
        return f"Boss, I couldn't reach the weather service for {city}."
    except Exception as e:
        return f"Boss, weather lookup failed for {city}: {e}"
