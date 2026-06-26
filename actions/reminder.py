# actions/reminder.py

import re
import subprocess
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path


# Multilingual minute/second/hour words -> English
_TIME_WORDS = {
    # English
    "minute": "min", "minutes": "min", "min": "min", "mins": "min",
    "second": "sec", "seconds": "sec", "sec": "sec", "secs": "sec",
    "hour": "hour", "hours": "hour", "hr": "hour", "hrs": "hour",
    "day": "day", "days": "day",
    # Tamil
    u"\u0ba8\u0bbf\u0bae\u0bbf\u0b9f\u0bae\u0bcd": "min",  # nimidam
    u"\u0ba8\u0bbf\u0bae\u0bbf\u0b9f": "min",               # nimid-
    u"\u0bb5\u0bbf\u0ba8\u0bbe\u0b9f\u0bbf": "sec",         # vinaadi (second)
    u"\u0bae\u0ba3\u0bbf": "hour",                           # mani (hour)
    u"\u0ba8\u0bbe\u0bb3\u0bcd": "day",                      # naal (day)
    # Hindi
    u"\u092e\u093f\u0928\u091f": "min",  # minat
    u"\u092e\u093f\u0928\u091f\u094d\u0938": "min",  # minats
    u"\u0938\u0947\u0915\u0902\u0921": "sec",  # second
    u"\u0918\u0902\u091f\u093e": "hour",  # ghanta
    u"\u0926\u093f\u0928": "day",  # din
    # Telugu
    u"\u0c28\u0c3f\u0c2e\u0c3f\u0c37\u0c02": "min",   # nimisham
    u"\u0c28\u0c3f\u0c2e\u0c3f\u0c37\u0c3e\u0c32\u0c41": "min",  # nimeshalu
    u"\u0c38\u0c46\u0c15\u0c28\u0c4d\u0c32\u0c41": "sec",  # seconds
    u"\u0c17\u0c02\u0c1f": "hour",  # ganta
    u"\u0c30\u0c4b\u0c1c\u0c41": "day",  # roju
    # Kannada
    u"\u0ca8\u0cbf\u0cae\u0cbf\u0cb7": "min",      # nimesha
    u"\u0ca8\u0cbf\u0cae\u0cbf\u0cb7\u0ca6\u0cb2\u0ccd\u0cb2\u0cbf": "min",  # nimeshadalli
    u"\u0cb8\u0cc6\u0c95\u0cbf\u0ca8\u0ccd\u200c\u0cb8\u0cc1": "sec",  # seconds
    u"\u0c97\u0c82\u0c9f\u0cc6": "hour",  # gante
    u"\u0ca6\u0cbf\u0ca8": "day",  # dina
}

# Multilingual 1-10 mapping
_NUM_WORDS = {
    # English
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    # Hindi
    u"\u090f\u0915": 1,  # ek
    u"\u0926\u094b": 2,  # do
    u"\u0924\u0940\u0928": 3,  # teen
    u"\u091a\u093e\u0930": 4,  # chaar
    u"\u092a\u093e\u0901\u091a": 5,  # paanch
    # Tamil
    u"\u0b92\u0ba9\u0bcd\u0bb1\u0bc1": 1,  # onru
    u"\u0b92\u0ba9\u0bcd\u0bb1": 1,         # onr-
    u"\u0b87\u0bb0\u0ba3\u0bcd\u0b9f\u0bc1": 2,  # irandu
    u"\u0bae\u0bc2\u0ba9\u0bcd\u0bb1\u0bc1": 3,  # munru
    u"\u0ba8\u0bbe\u0ba9\u0bcd\u0b95\u0bc1": 4,  # nangu
    u"\u0b85\u0ba8\u0bcd\u0ba4\u0bbf\u0ba8\u0bcd\u0ba4\u0bc2": 5,  # anthingu (error - this is actually "and 5"?)
    # Telugu
    u"\u0c12\u0c15\u0c1f\u0c3f": 1,  # okati
    u"\u0c30\u0c46\u0c02\u0c21\u0c41": 2,  # rendu
    u"\u0c2e\u0c42\u0c21\u0c41": 3,  # moodu
    u"\u0c28\u0c3e\u0c32\u0c41\u0c17\u0c41": 4,  # nalugu
    u"\u0c10\u0c26\u0c41": 5,  # aidu
    # Kannada
    u"\u0c92\u0c82\u0ca6\u0cc1": 1,  # ondu
    u"\u0c92\u0c82\u0ca6": 1,         # ond-
    u"\u0c8e\u0cb0\u0ca1\u0cc1": 2,  # eradu
    u"\u0cae\u0cc2\u0cb0\u0cc1": 3,  # mooru
    u"\u0ca8\u0cbe\u0cb2\u0ccd\u0c95\u0cc1": 4,  # naalku
    u"\u0c90\u0ca6\u0cc1": 5,  # aidu
}

# Mapping from Unicode digits for Indian languages
_INDIC_DIGITS = {
    u"\u0966": 0, u"\u0967": 1, u"\u0968": 2, u"\u0969": 3, u"\u096a": 4,  # Devanagari
    u"\u096b": 5, u"\u096c": 6, u"\u096d": 7, u"\u096e": 8, u"\u096f": 9,
    u"\u0be6": 0, u"\u0be7": 1, u"\u0be8": 2, u"\u0be9": 3, u"\u0bea": 4,  # Tamil
    u"\u0beb": 5, u"\u0bec": 6, u"\u0bed": 7, u"\u0bee": 8, u"\u0bef": 9,
    u"\u0c66": 0, u"\u0c67": 1, u"\u0c68": 2, u"\u0c69": 3, u"\u0c6a": 4,  # Telugu
    u"\u0c6b": 5, u"\u0c6c": 6, u"\u0c6d": 7, u"\u0c6e": 8, u"\u0c6f": 9,
    u"\u0ce6": 0, u"\u0ce7": 1, u"\u0ce8": 2, u"\u0ce9": 3, u"\u0cea": 4,  # Kannada
    u"\u0ceb": 5, u"\u0cec": 6, u"\u0ced": 7, u"\u0cee": 8, u"\u0cef": 9,
}


def _normalize_number(text: str) -> str:
    """Replace word numbers and indic digits with ASCII digits."""
    # Replace indic digits
    for indic, digit in _INDIC_DIGITS.items():
        text = text.replace(indic, str(digit))
    # Replace word numbers (case-insensitive)
    words = text.lower().split()
    normalized = []
    for w in words:
        if w in _NUM_WORDS:
            normalized.append(str(_NUM_WORDS[w]))
        else:
            normalized.append(w)
    return " ".join(normalized)


def _parse_duration(text: str) -> int | None:
    """Parse a relative duration string into seconds. Returns None if no match."""
    if not text:
        return None
    text = _normalize_number(text)
    t = text.lower().strip()

    # "now" -> 60 seconds
    if t == "now" or t == u"\u0905\u092d\u0940" or t == u"\u0b87\u0baa\u0bcd\u0baa\u0bcb\u0ba4\u0bc1" or t == u"\u0c07\u0c2a\u0c4d\u0c2a\u0c41\u0c21\u0c41":
        return 60

    # Patterns: "in 5 minutes", "after 1 hour", "5 min", "5m", etc.
    patterns = [
        (r"(?:in|after|later)\s+(\d+)\s*(minutes?|mins?|seconds?|secs?|hours?|hrs?|days?|m|s|h|d)\b", 1),
        (r"(\d+)\s*(minutes?|mins?|seconds?|secs?|hours?|hrs?|days?|m|s|h|d)\s*(?:later|from now)?\b", 1),
    ]

    for pat, _ in patterns:
        m = re.search(pat, t)
        if m:
            num = int(m.group(1))
            unit = m.group(2).lower()
            if unit in ("sec", "secs", "second", "seconds", "s"):
                return max(num, 1)
            elif unit in ("min", "mins", "minute", "minutes", "m"):
                return num * 60
            elif unit in ("hour", "hours", "hr", "hrs", "h"):
                return num * 3600
            elif unit in ("day", "days", "d"):
                return num * 86400
            return None

    # Try to find a number followed by a time word (multilingual)
    # e.g. "5 నిమిషాలు" (5 minutes in Telugu)
    num_match = re.search(r"(\d+)\s*(.+)$", t)
    if num_match:
        num = int(num_match.group(1))
        rest = num_match.group(2).strip().rstrip(".!")
        # Check rest against time words
        if rest in _TIME_WORDS:
            unit = _TIME_WORDS[rest]
            if unit == "min":
                return num * 60
            elif unit == "sec":
                return max(num, 1)
            elif unit == "hour":
                return num * 3600
            elif unit == "day":
                return num * 86400

    return None


def _parse_reminder_params(params: dict, raw_input: str = "") -> tuple:
    """Extract absolute datetime and message from parameters and raw text.

    Returns (target_datetime, message) or (None, error_string).
    """
    date_str = params.get("date", "").strip()
    time_str = params.get("time", "").strip()
    message = params.get("message", "Reminder").strip()

    # If exact date+time provided, use them
    if date_str and time_str:
        try:
            target = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
            return target, message
        except ValueError:
            pass

    # Try to parse relative time from message or combined input
    combined = f"{message} {raw_input} {params.get('delay', '')}"
    seconds = _parse_duration(combined)
    if seconds is not None:
        target = datetime.now() + timedelta(seconds=seconds)
        # Extract a cleaner message (remove the time part)
        clean_msg = message
        if clean_msg in ("Reminder", "") and raw_input:
            clean_msg = raw_input
        return target, clean_msg

    # Try parsing date/time from datetime parameter (one string)
    dt_str = params.get("datetime", "").strip()
    if dt_str:
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d/%m/%Y %H:%M", "%m/%d/%Y %H:%M"):
            try:
                return datetime.strptime(dt_str, fmt), message
            except ValueError:
                pass

    return None, "I need a date and time, or a relative time like 'in 5 minutes'."


def reminder(
    parameters: dict,
    response: str | None = None,
    player=None,
    session_memory=None
) -> str:
    """
    Sets a timed reminder using Windows Task Scheduler.

    parameters:
        - date    (str) YYYY-MM-DD
        - time    (str) HH:MM
        - message (str)
        - delay   (str) Relative time like "5 minutes" or "1 hour"
        - datetime (str) Combined datetime like "2024-01-01 14:30"

    Also supports natural language in message:
        "remind me in 5 minutes to check email"
        "in 1 hour take a break"
        "after 30 mins meeting"
        "వన్ మినిట్ రిమైండ్" (Telugu)
        "ಒಂದು ನಿಮಿಷದಲ್ಲಿ ನೆನಪಿಸು" (Kannada)

    Returns a result string -- Live API voices it automatically.
    No edge_speak needed.
    """

    raw_input = response or parameters.get("raw_input", "")
    parse_result = _parse_reminder_params(parameters, raw_input)

    if parse_result[0] is None:
        return parse_result[1]

    target_dt, message = parse_result

    if target_dt <= datetime.now():
        return "That time is already in the past."

    date_str = target_dt.strftime("%Y-%m-%d")
    time_str = target_dt.strftime("%H:%M")

    try:
        task_name    = f"MARKReminder_{target_dt.strftime('%Y%m%d_%H%M')}"
        safe_message = message.replace('"', '').replace("'", "").strip()[:200]

        python_exe = sys.executable
        if python_exe.lower().endswith("python.exe"):
            pythonw = python_exe.replace("python.exe", "pythonw.exe")
            if os.path.exists(pythonw):
                python_exe = pythonw

        temp_dir      = os.environ.get("TEMP") or os.environ.get("TMP") or str(Path(tempfile.gettempdir()))
        notify_script = os.path.join(temp_dir, f"{task_name}.pyw")
        project_root  = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..")
        )

        script_code = f'''import sys, os, time
sys.path.insert(0, r"{project_root}")

try:
    import winsound
    for freq in [800, 1000, 1200]:
        winsound.Beep(freq, 200)
        time.sleep(0.1)
except Exception:
    pass

try:
    from win10toast import ToastNotifier
    ToastNotifier().show_toast(
        "MARK Reminder",
        "{safe_message}",
        duration=15,
        threaded=False
    )
except Exception:
    try:
        import subprocess
        subprocess.run(["msg", "*", "/TIME:30", "{safe_message}"])
    except Exception:
        pass

time.sleep(3)
try:
    os.remove(__file__)
except Exception:
    pass
'''
        with open(notify_script, "w", encoding="utf-8") as f:
            f.write(script_code)

        xml_content = f'''<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>MARK Reminder: {safe_message}</Description>
  </RegistrationInfo>
  <Triggers>
    <TimeTrigger>
      <StartBoundary>{target_dt.strftime("%Y-%m-%dT%H:%M:%S")}</StartBoundary>
      <Enabled>true</Enabled>
    </TimeTrigger>
  </Triggers>
  <Actions>
    <Exec>
      <Command>{python_exe}</Command>
      <Arguments>"{notify_script}"</Arguments>
    </Exec>
  </Actions>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <WakeToRun>true</WakeToRun>
    <ExecutionTimeLimit>PT5M</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Principals>
    <Principal>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
</Task>'''

        xml_path = os.path.join(temp_dir, f"{task_name}.xml")
        with open(xml_path, "w", encoding="utf-16") as f:
            f.write(xml_content)

        result = subprocess.run(
            ["schtasks", "/Create", "/TN", task_name, "/XML", xml_path, "/F"],
            capture_output=True, text=True
        )

        try:
            os.remove(xml_path)
        except Exception:
            pass

        if result.returncode != 0:
            err = result.stderr.strip() or result.stdout.strip()
            print(f"[Reminder] [FAIL] schtasks failed: {err}")
            try:
                os.remove(notify_script)
            except Exception:
                pass
            return "I couldn't schedule the reminder due to a system error."

        if player:
            player.write_log(f"[reminder] set for {date_str} {time_str}")
            try:
                player.notify("IRIS", f"Reminder set for {target_dt.strftime('%b %d at %I:%M %p')}")
            except Exception:
                pass

        return f"Reminder set for {target_dt.strftime('%B %d at %I:%M %p')}."

    except ValueError:
        return "I couldn't understand that date or time format."

    except Exception as e:
        return f"Something went wrong while scheduling the reminder: {str(e)[:80]}"