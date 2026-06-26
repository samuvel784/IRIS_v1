from tools import TOOL_DECLARATIONS as NEW_TOOL_DECLARATIONS

TOOL_DECLARATIONS = [
    {
        "name": "open_app",
        "description": (
            "Opens any application on the Windows computer. "
            "Use this whenever the user asks to open, launch, or start any app, "
            "website, or program. Always call this tool -- never just say you opened it."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "app_name": {
                    "type": "STRING",
                    "description": "Exact name of the application (e.g. 'WhatsApp', 'Chrome', 'Spotify')"
                }
            },
            "required": ["app_name"]
        }
    },
    {
        "name": "web_search",
        "description": "Searches the web for any information.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "query":  {"type": "STRING", "description": "Search query"},
                "mode":   {"type": "STRING", "description": "search (default) or compare"},
                "items":  {"type": "ARRAY", "items": {"type": "STRING"}, "description": "Items to compare"},
                "aspect": {"type": "STRING", "description": "price | specs | reviews"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "weather_report",
        "description": "Gives the weather report to user",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "city": {"type": "STRING", "description": "City name"}
            },
            "required": ["city"]
        }
    },
    {
        "name": "send_message",
        "description": "Sends a text message via WhatsApp, Telegram, or other messaging platform.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "receiver":     {"type": "STRING", "description": "Recipient contact name"},
                "message_text": {"type": "STRING", "description": "The message to send"},
                "platform":     {"type": "STRING", "description": "Platform: WhatsApp, Telegram, etc."}
            },
            "required": ["receiver", "message_text", "platform"]
        }
    },
    {
        "name": "reminder",
        "description": (
            "Sets a timed reminder using Windows Task Scheduler. "
            "Supports exact dates (date+time) OR relative times in the message/delay field. "
            "Relative examples: 'in 5 minutes', 'after 1 hour', '30 sec', '10m', 'now'. "
            "Works with multilingual input (Tamil, Hindi, Telugu, Kannada). "
            "Message is optional for relative reminders."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "date":    {"type": "STRING", "description": "Date in YYYY-MM-DD format (optional if using relative time)"},
                "time":    {"type": "STRING", "description": "Time in HH:MM format 24h (optional if using relative time)"},
                "delay":   {"type": "STRING", "description": "Relative time string like '5 minutes', '1 hour', '30 sec'"},
                "message": {"type": "STRING", "description": "Reminder message text (optional for relative reminders)"},
                "datetime": {"type": "STRING", "description": "Combined datetime like '2024-01-01 14:30'"}
            },
            "required": []
        }
    },
    {
        "name": "youtube_video",
        "description": (
            "Controls YouTube. Use for: playing videos, summarizing a video's content, "
            "getting video info, or showing trending videos."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {"type": "STRING", "description": "play | summarize | get_info | trending (default: play)"},
                "query":  {"type": "STRING", "description": "Search query for play action"},
                "save":   {"type": "BOOLEAN", "description": "Save summary to Notepad (summarize only)"},
                "region": {"type": "STRING", "description": "Country code for trending e.g. TR, US"},
                "url":    {"type": "STRING", "description": "Video URL for get_info action"},
            },
            "required": []
        }
    },
    {
        "name": "screen_process",
        "description": (
            "Captures and analyzes the screen or webcam image. "
            "MUST be called when user asks what is on screen, what you see, "
            "analyze my screen, look at camera, etc. "
            "You have NO visual ability without this tool. "
            "After calling this tool, stay SILENT -- the vision module speaks directly."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "angle": {"type": "STRING", "description": "'screen' to capture display, 'camera' for webcam. Default: 'screen'"},
                "text":  {"type": "STRING", "description": "The question or instruction about the captured image"}
            },
            "required": ["text"]
        }
    },
    {
        "name": "computer_settings",
        "description": (
            "Controls the computer: volume, brightness, window management, keyboard shortcuts, "
            "typing text on screen, closing apps, fullscreen, dark mode, WiFi, restart, shutdown, "
            "scrolling, tab management, zoom, screenshots, lock screen, refresh/reload page. "
            "Use for ANY single computer control command. NEVER route to agent_task."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action":      {"type": "STRING", "description": "The action to perform"},
                "description": {"type": "STRING", "description": "Natural language description of what to do"},
                "value":       {"type": "STRING", "description": "Optional value: volume level, text to type, etc."}
            },
            "required": []
        }
    },
    {
        "name": "browser_control",
        "description": (
            "Controls the web browser. Use for: opening websites, searching the web, "
            "clicking elements, filling forms, scrolling, any web-based task."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action":      {"type": "STRING", "description": "go_to | search | click | type | scroll | fill_form | smart_click | smart_type | get_text | press | close | new_tab | switch_tab | list_tabs | close_tab | screenshot | go_back | execute_js | get_html"},
                "url":         {"type": "STRING", "description": "URL for go_to / new_tab action"},
                "query":       {"type": "STRING", "description": "Search query for search action"},
                "engine":      {"type": "STRING", "description": "Search engine: google | bing | duckduckgo (default: google)"},
                "selector":    {"type": "STRING", "description": "CSS selector for click/type"},
                "text":        {"type": "STRING", "description": "Text to click or type"},
                "description": {"type": "STRING", "description": "Element description for smart_click/smart_type"},
                "direction":   {"type": "STRING", "description": "up or down for scroll"},
                "amount":      {"type": "NUMBER", "description": "Scroll amount in pixels (default: 500)"},
                "key":         {"type": "STRING", "description": "Key name for press action"},
                "incognito":   {"type": "BOOLEAN", "description": "Open in private/incognito mode"},
                "index":       {"type": "NUMBER", "description": "Tab index for switch_tab"},
                "path":        {"type": "STRING", "description": "File path for screenshot (optional auto-named)"},
                "code":        {"type": "STRING", "description": "JavaScript code for execute_js"},
                "fields":      {"type": "STRING", "description": "JSON dict of {selector: value} pairs for fill_form"},
                "clear_first": {"type": "BOOLEAN", "description": "Clear input before typing (default: true)"},
            },
            "required": ["action"]
        }
    },
    {
        "name": "file_controller",
        "description": "Manages files and folders: list, create, delete, move, copy, rename, read, write, find, disk usage.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action":      {"type": "STRING", "description": "list | create_file | create_folder | delete | move | copy | rename | read | write | find | largest | disk_usage | organize_desktop | info"},
                "path":        {"type": "STRING", "description": "File/folder path or shortcut: desktop, downloads, documents, home"},
                "destination": {"type": "STRING", "description": "Destination path for move/copy"},
                "new_name":    {"type": "STRING", "description": "New name for rename"},
                "content":     {"type": "STRING", "description": "Content for create_file/write"},
                "name":        {"type": "STRING", "description": "File name to search for"},
                "extension":   {"type": "STRING", "description": "File extension to search (e.g. .pdf)"},
                "count":       {"type": "INTEGER", "description": "Number of results for largest"},
            },
            "required": ["action"]
        }
    },
    {
        "name": "desktop_control",
        "description": "Controls the desktop: wallpaper, organize, clean, list, stats.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {"type": "STRING", "description": "wallpaper | wallpaper_url | organize | clean | list | stats | task"},
                "path":   {"type": "STRING", "description": "Image path for wallpaper"},
                "url":    {"type": "STRING", "description": "Image URL for wallpaper_url"},
                "mode":   {"type": "STRING", "description": "by_type or by_date for organize"},
                "task":   {"type": "STRING", "description": "Natural language desktop task"},
            },
            "required": ["action"]
        }
    },
    {
        "name": "code_helper",
        "description": "Writes, edits, explains, runs, or builds code files.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action":      {"type": "STRING", "description": "write | edit | explain | run | build | auto (default: auto)"},
                "description": {"type": "STRING", "description": "What the code should do or what change to make"},
                "language":    {"type": "STRING", "description": "Programming language (default: python)"},
                "output_path": {"type": "STRING", "description": "Where to save the file"},
                "file_path":   {"type": "STRING", "description": "Path to existing file for edit/explain/run/build"},
                "code":        {"type": "STRING", "description": "Raw code string for explain"},
                "args":        {"type": "STRING", "description": "CLI arguments for run/build"},
                "timeout":     {"type": "INTEGER", "description": "Execution timeout in seconds (default: 30)"},
            },
            "required": ["action"]
        }
    },
    {
        "name": "dev_agent",
        "description": "Builds complete multi-file projects from scratch: plans, writes files, installs deps, opens VSCode, runs and fixes errors.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "description":  {"type": "STRING", "description": "What the project should do"},
                "language":     {"type": "STRING", "description": "Programming language (default: python)"},
                "project_name": {"type": "STRING", "description": "Optional project folder name"},
                "timeout":      {"type": "INTEGER", "description": "Run timeout in seconds (default: 30)"},
            },
            "required": ["description"]
        }
    },
    {
        "name": "agent_task",
        "description": (
            "Executes complex multi-step tasks requiring multiple different tools. "
            "Examples: 'research X and save to file', 'find and organize files'. "
            "DO NOT use for single commands. NEVER use for Steam/Epic -- use game_updater."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "goal":     {"type": "STRING", "description": "Complete description of what to accomplish"},
                "priority": {"type": "STRING", "description": "low | normal | high (default: normal)"}
            },
            "required": ["goal"]
        }
    },
    {
        "name": "computer_control",
        "description": "Direct computer control: type, click, hotkeys, scroll, move mouse, screenshots, find elements on screen.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action":      {"type": "STRING", "description": "type | smart_type | click | double_click | right_click | hotkey | press | scroll | move | copy | paste | screenshot | wait | clear_field | focus_window | screen_find | screen_click | random_data | user_data"},
                "text":        {"type": "STRING", "description": "Text to type or paste"},
                "x":           {"type": "INTEGER", "description": "X coordinate"},
                "y":           {"type": "INTEGER", "description": "Y coordinate"},
                "x1":          {"type": "INTEGER", "description": "Start X for drag action"},
                "y1":          {"type": "INTEGER", "description": "Start Y for drag action"},
                "x2":          {"type": "INTEGER", "description": "End X for drag action"},
                "y2":          {"type": "INTEGER", "description": "End Y for drag action"},
                "keys":        {"type": "STRING", "description": "Key combination e.g. 'ctrl+c'"},
                "key":         {"type": "STRING", "description": "Single key e.g. 'enter'"},
                "direction":   {"type": "STRING", "description": "up | down | left | right"},
                "amount":      {"type": "INTEGER", "description": "Scroll amount (default: 3)"},
                "seconds":     {"type": "NUMBER",  "description": "Seconds to wait"},
                "title":       {"type": "STRING",  "description": "Window title for focus_window"},
                "description": {"type": "STRING",  "description": "Element description for screen_find/screen_click"},
                "type":        {"type": "STRING",  "description": "Data type for random_data"},
                "field":       {"type": "STRING",  "description": "Field for user_data: name|email|city"},
                "clear_first": {"type": "BOOLEAN", "description": "Clear field before typing (default: true)"},
                "path":        {"type": "STRING",  "description": "Save path for screenshot"},
            },
            "required": ["action"]
        }
    },
    {
        "name": "game_updater",
        "description": (
            "THE ONLY tool for ANY Steam or Epic Games request. "
            "Use for: installing, downloading, updating games, listing installed games, "
            "checking download status, scheduling updates. "
            "ALWAYS call directly for any Steam/Epic/game request. "
            "NEVER use agent_task, browser_control, or web_search for Steam/Epic."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action":    {"type": "STRING",  "description": "update | install | list | download_status | schedule | cancel_schedule | schedule_status (default: update)"},
                "platform":  {"type": "STRING",  "description": "steam | epic | both (default: both)"},
                "game_name": {"type": "STRING",  "description": "Game name (partial match supported)"},
                "app_id":    {"type": "STRING",  "description": "Steam AppID for install (optional)"},
                "hour":      {"type": "INTEGER", "description": "Hour for scheduled update 0-23 (default: 3)"},
                "minute":    {"type": "INTEGER", "description": "Minute for scheduled update 0-59 (default: 0)"},
                "shutdown_when_done": {"type": "BOOLEAN", "description": "Shut down PC when download finishes"},
            },
            "required": []
        }
    },
    {
        "name": "flight_finder",
        "description": "Searches Google Flights and speaks the best options.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "origin":      {"type": "STRING",  "description": "Departure city or airport code"},
                "destination": {"type": "STRING",  "description": "Arrival city or airport code"},
                "date":        {"type": "STRING",  "description": "Departure date (any format)"},
                "return_date": {"type": "STRING",  "description": "Return date for round trips"},
                "passengers":  {"type": "INTEGER", "description": "Number of passengers (default: 1)"},
                "cabin":       {"type": "STRING",  "description": "economy | premium | business | first"},
                "save":        {"type": "BOOLEAN", "description": "Save results to Notepad"},
            },
            "required": ["origin", "destination", "date"]
        }
    },
    {
        "name": "file_processor",
        "description": (
            "Processes any file that the user has uploaded or dropped onto the interface. "
            "Use this when the user refers to an uploaded file and wants an action on it. "
            "Supports: images (describe/ocr/resize/compress/convert), "
            "PDFs (summarize/extract_text/to_word), "
            "Word docs & text files (summarize/fix/reformat/translate), "
            "CSV/Excel (analyze/stats/filter/sort/convert), "
            "JSON/XML (validate/format/analyze), "
            "code files (explain/review/fix/optimize/run/document/test), "
            "audio (transcribe/trim/convert/info), "
            "video (trim/extract_audio/extract_frame/compress/transcribe/info), "
            "archives (list/extract), "
            "presentations (summarize/extract_text). "
            "ALWAYS call this tool when a file has been uploaded and the user gives a command about it. "
            "If the user's command is ambiguous, pick the most logical action for that file type."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "file_path": {
                    "type": "STRING",
                    "description": "Full path to the uploaded file. Leave empty to use the currently uploaded file."
                },
                "action": {
                    "type": "STRING",
                    "description": (
                        "What to do with the file. Examples by type:\n"
                        "image: describe | ocr | resize | compress | convert | info\n"
                        "pdf: summarize | extract_text | to_word | info\n"
                        "docx/txt: summarize | fix | reformat | translate_hint | word_count | to_bullet\n"
                        "csv/excel: analyze | stats | filter | sort | convert | info\n"
                        "json: validate | format | analyze | to_csv\n"
                        "code: explain | review | fix | optimize | run | document | test\n"
                        "audio: transcribe | trim | convert | info\n"
                        "video: trim | extract_audio | extract_frame | compress | transcribe | info | convert\n"
                        "archive: list | extract\n"
                        "pptx: summarize | extract_text | analyze"
                    )
                },
                "instruction": {
                    "type": "STRING",
                    "description": "Free-form instruction if action doesn't cover it. E.g. 'translate this to Turkish', 'find all email addresses'"
                },
                "format": {
                    "type": "STRING",
                    "description": "Target format for conversion. E.g. 'mp3', 'pdf', 'csv', 'png'"
                },
                "width":     {"type": "INTEGER", "description": "Target width for image resize"},
                "height":    {"type": "INTEGER", "description": "Target height for image resize"},
                "scale":     {"type": "NUMBER",  "description": "Scale factor for image resize (e.g. 0.5)"},
                "quality":   {"type": "INTEGER", "description": "Quality 1-100 for image/video compress"},
                "start":     {"type": "STRING",  "description": "Start time for trim: seconds or HH:MM:SS"},
                "end":       {"type": "STRING",  "description": "End time for trim: seconds or HH:MM:SS"},
                "timestamp": {"type": "STRING",  "description": "Timestamp for video frame extraction HH:MM:SS"},
                "column":    {"type": "STRING",  "description": "Column name for CSV filter/sort"},
                "value":     {"type": "STRING",  "description": "Filter value for CSV filter"},
                "condition": {"type": "STRING",  "description": "Filter condition: equals|contains|gt|lt"},
                "ascending": {"type": "BOOLEAN", "description": "Sort order for CSV sort (default: true)"},
                "save":      {"type": "BOOLEAN", "description": "Save result to file (default: true)"},
                "destination": {"type": "STRING", "description": "Output folder for archive extract"},
            },
            "required": []
        }
    },
    {
        "name": "shutdown_iris",
        "description": (
            "Shuts down the assistant completely. "
            "Call this when the user expresses intent to end the conversation, "
            "close the assistant, say goodbye, or stop Iris. "
            "The user can say this in ANY language."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {},
        }
    },
    {
        "name": "save_memory",
        "description": (
            "Save an important personal fact about the user to long-term memory. "
            "Call this silently whenever the user reveals something worth remembering: "
            "name, age, city, job, preferences, hobbies, relationships, projects, or future plans. "
            "Do NOT call for: weather, reminders, searches, or one-time commands. "
            "Do NOT announce that you are saving -- just call it silently. "
            "Values must be in English regardless of the conversation language."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "category": {
                    "type": "STRING",
                    "description": (
                        "identity -- name, age, birthday, city, job, language, nationality | "
                        "preferences -- favorite food/color/music/film/game/sport, hobbies | "
                        "projects -- active projects, goals, things being built | "
                        "relationships -- friends, family, partner, colleagues | "
                        "wishes -- future plans, things to buy, travel dreams | "
                        "notes -- habits, schedule, anything else worth remembering"
                    )
                },
                "key":   {"type": "STRING", "description": "Short snake_case key (e.g. name, favorite_food, sister_name)"},
                "value": {"type": "STRING", "description": "Concise value in English (e.g. blue, pizza, older sister)"},
            },
            "required": ["category", "key", "value"]
        }
    },
    {
        "name": "search_memory",
        "description": "Search the long-term memory for facts about the user. Use this when you need to recall something you previously saved, or when the user asks 'what do you know about me?'.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "query": {"type": "STRING", "description": "Search term to match against memory keys and values"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "forget_memory",
        "description": "Delete a specific fact from long-term memory by key and category.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "key": {"type": "STRING", "description": "Memory key to delete (e.g. name, favorite_food)"},
                "category": {"type": "STRING", "description": "Category: identity, preferences, projects, relationships, wishes, notes (default: notes)"}
            },
            "required": ["key"]
        }
    },
    {
        "name": "cmd_control",
        "description": "Runs system commands or scripts to accomplish Windows tasks. Use this for tasks that require running commands, opening system tools, or automating Windows workflows.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "task": {"type": "STRING", "description": "Natural language description of the task to accomplish"}
            },
            "required": ["task"]
        }
    },
    {
        "name": "rag_search",
        "description": "Searches the local knowledge base (indexed documents, notes, code) for information. Use when the user asks about their own files, documents, or previously saved content.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "query": {"type": "STRING", "description": "The search query"},
                "top_k": {"type": "INTEGER", "description": "Number of results (default: 3)"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "set_voice",
        "description": "Changes IRIS's voice. Available voices: Puck, Charon, Kore, Fenrir, Despina, Aoede.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "voice": {"type": "STRING", "description": "Voice name: Puck, Charon, Kore, Fenrir, Despina, or Aoede"}
            },
            "required": ["voice"]
        }
    },
    {
        "name": "get_tool_stats",
        "description": "Returns usage statistics for all tools -- how many times each was called, success rate, and average execution time.",
        "parameters": {
            "type": "OBJECT",
            "properties": {}
        }
    },
    {
        "name": "undo_last_action",
        "description": "Undoes the last destructive action if possible. Currently supports: undo file delete, undo file rename, undo file move. Call with no arguments to undo the most recent action.",
        "parameters": {
            "type": "OBJECT",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "index_knowledge_base",
        "description": "Indexes a file or folder into the local knowledge base so IRIS can search it later.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "path": {"type": "STRING", "description": "Path to file or folder to index"},
                "pattern": {"type": "STRING", "description": "File pattern for folders e.g. *.txt,*.md (default: *.txt,*.md,*.py)"}
            },
            "required": ["path"]
        }
    },
]

TOOL_DECLARATIONS.extend(NEW_TOOL_DECLARATIONS)

TOOL_DECLARATIONS.append({
    "name": "classify_request",
    "description": "Classifies a user request into a category (command, coding, vision, memory, knowledge) so IRIS can route it to the optimal model. Use this when uncertain about the nature of a request.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "text": {"type": "STRING", "description": "The user request text to classify"},
        },
        "required": ["text"]
    }
})
TOOL_DECLARATIONS.append({
    "name": "get_analytics_stats",
    "description": "Returns IRIS usage analytics: total commands, total tool calls, average response time, commands today, top tools used, top errors. Use this to show the user their usage statistics.",
    "parameters": {
        "type": "OBJECT",
        "properties": {},
        "required": []
    }
})

TOOL_DECLARATIONS.append({
    "name": "query_audit_log",
    "description": "Search IRIS audit log by tool name, date, or keyword. Returns recent matching entries.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "tool_name": {"type": "STRING", "description": "Filter by tool name (optional)"},
            "keyword": {"type": "STRING", "description": "Search in args/result text (optional)"},
            "limit": {"type": "INTEGER", "description": "Max results (default: 20)"},
        },
        "required": []
    }
})

TOOL_DECLARATIONS.append({
    "name": "plan_task",
    "description": "Decompose a complex goal into sub-tasks and execute them using specialized sub-agents. Use for multi-step tasks like 'research and write a report', 'find files and process them', or complex multi-tool workflows.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "goal": {"type": "STRING", "description": "The complex goal to decompose and execute"},
        },
        "required": ["goal"]
    }
})
TOOL_DECLARATIONS.append({
    "name": "get_plan_status",
    "description": "Check the status and results of a previously submitted multi-agent plan.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "plan_id": {"type": "STRING", "description": "The plan ID returned by plan_task"},
        },
        "required": ["plan_id"]
    }
})

TOOL_DECLARATIONS.append({
    "name": "locate_on_screen",
    "description": "Find objects or text on the user's screen using AI vision. Describe what you're looking for (e.g. 'the search bar', 'a red button', 'the settings icon') and it will return coordinates if found.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "description": {"type": "STRING", "description": "What to look for on screen (e.g. 'search bar', 'submit button', 'calculator app window')"},
        },
        "required": ["description"]
    }
})
TOOL_DECLARATIONS.append({
    "name": "query_camera_vision",
    "description": "Analyze the camera feed in real-time using AI vision. Describe what you want to detect (e.g. 'a person', 'a phone', 'how many fingers') and it will return detection results.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "description": {"type": "STRING", "description": "What to detect in the camera view (e.g. 'a person', 'any objects on desk', 'hand gestures')"},
        },
        "required": ["description"]
    }
})

TOOL_DECLARATIONS.append({
    "name": "consolidate_memory",
    "description": "Summarize and consolidate old or small memory entries into compact summaries to free up space and keep long-term memory organized. Safe to call periodically.",
    "parameters": {
        "type": "OBJECT",
        "properties": {},
        "required": []
    }
})
TOOL_DECLARATIONS.append({
    "name": "get_episodic_memory",
    "description": "Retrieve summaries of recent conversation sessions so you can recall what was discussed in previous interactions. Useful when the user asks 'what did we talk about last time?'.",
    "parameters": {
        "type": "OBJECT",
        "properties": {},
        "required": []
    }
})

TOOL_DECLARATIONS.append({
    "name": "toggle_autostart",
    "description": "Enable or disable IRIS starting automatically with Windows. Call with 'on' or 'off'.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "state": {"type": "STRING", "description": "'on' to enable autostart, 'off' to disable"}
        },
        "required": ["state"]
    }
})
TOOL_DECLARATIONS.append({
    "name": "get_autostart_status",
    "description": "Check whether IRIS is configured to start automatically with Windows.",
    "parameters": {
        "type": "OBJECT",
        "properties": {},
        "required": []
    }
})

TOOL_DECLARATIONS.append({
    "name": "get_clipboard_intelligence",
    "description": "Analyze recent clipboard history and return categorized patterns (URLs, file paths, code snippets). Useful for understanding what the user has been copying.",
    "parameters": {
        "type": "OBJECT",
        "properties": {},
        "required": []
    }
})

TOOL_DECLARATIONS.append({
    "name": "get_workflow_patterns",
    "description": "Analyze recent user interactions to detect recurring patterns and suggest workflow optimizations. Returns patterns like frequently used tool chains, repeated command sequences, and common intents.",
    "parameters": {
        "type": "OBJECT",
        "properties": {},
        "required": []
    }
})

TOOL_DECLARATIONS.append({
    "name": "send_email",
    "description": "Sends an email via SMTP. Requires SMTP to be configured first. Use when the user asks to send, compose, or write an email.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "to":      {"type": "STRING", "description": "Recipient email address"},
            "subject": {"type": "STRING", "description": "Email subject line"},
            "body":    {"type": "STRING", "description": "Email body content"},
            "cc":      {"type": "STRING", "description": "CC recipient email (optional)"},
        },
        "required": ["to", "subject", "body"]
    }
})
TOOL_DECLARATIONS.append({
    "name": "read_email",
    "description": "Reads recent emails from the configured email account. Use when the user asks to check, read, or see their emails/inbox.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "folder": {"type": "STRING", "description": "Folder to read from (default: INBOX)"},
            "limit":  {"type": "INTEGER", "description": "Number of recent emails to fetch (default: 5, max: 20)"},
        },
        "required": []
    }
})

TOOL_DECLARATIONS.append({
    "name": "calendar_service",
    "description": "Manages Google Calendar: get upcoming events, create new events, authorize OAuth, or save API credentials.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "get_events | create_event | authorize | configure"},
            "max_results": {"type": "INTEGER", "description": "Max events to return (default: 10)"},
            "summary": {"type": "STRING", "description": "Event title (for create_event)"},
            "start_time": {"type": "STRING", "description": "Start time ISO 8601 (for create_event)"},
            "end_time": {"type": "STRING", "description": "End time ISO 8601 (for create_event)"},
            "description": {"type": "STRING", "description": "Event description (for create_event)"},
            "client_id": {"type": "STRING", "description": "Google OAuth client ID (for configure)"},
            "client_secret": {"type": "STRING", "description": "Google OAuth client secret (for configure)"},
        },
        "required": ["action"]
    }
})

TOOL_DECLARATIONS.append({
    "name": "spotify_service",
    "description": "Controls Spotify: play, pause, skip, search tracks, show now playing, or authorize OAuth.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "play | pause | next | previous | search | status | authorize | configure"},
            "query": {"type": "STRING", "description": "Search query (for search action)"},
            "limit": {"type": "INTEGER", "description": "Max search results (default: 5)"},
            "uri": {"type": "STRING", "description": "Spotify track URI (for play action)"},
            "client_id": {"type": "STRING", "description": "Spotify client ID (for configure)"},
            "client_secret": {"type": "STRING", "description": "Spotify client secret (for configure)"},
        },
        "required": ["action"]
    }
})

TOOL_DECLARATIONS.append({
    "name": "telegram_service",
    "description": "Sends messages via Telegram Bot API and manages the bot connection. Use for sending Telegram messages, configuring the bot, or finding chat IDs.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "send_message | configure | get_chats"},
            "chat_id": {"type": "STRING", "description": "Telegram chat ID (for send_message)"},
            "text": {"type": "STRING", "description": "Message text (for send_message)"},
            "token": {"type": "STRING", "description": "Bot token from @BotFather (for configure)"},
        },
        "required": ["action"]
    }
})

TOOL_DECLARATIONS.append({
    "name": "database_service",
    "description": "Queries SQL databases (SQLite, PostgreSQL, MySQL). Can list tables, describe columns, and run SQL queries.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "query | list_tables | describe_table | configure"},
            "database": {"type": "STRING", "description": "Database config name (default: 'default')"},
            "sql": {"type": "STRING", "description": "SQL query (for query action)"},
            "table": {"type": "STRING", "description": "Table name (for describe_table)"},
            "engine": {"type": "STRING", "description": "sqlite | postgresql | mysql (for configure)"},
            "host": {"type": "STRING", "description": "Database host (for configure)"},
            "port": {"type": "INTEGER", "description": "Database port (for configure)"},
            "db_name": {"type": "STRING", "description": "Database name (for configure)"},
            "user": {"type": "STRING", "description": "Database user (for configure)"},
            "password": {"type": "STRING", "description": "Database password (for configure)"},
        },
        "required": ["action"]
    }
})

TOOL_DECLARATIONS.append({
    "name": "dashboard_control",
    "description": "Starts or stops the IRIS web dashboard (localhost:8766). Use when user asks for a web interface, dashboard, or admin panel.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "start | stop"},
            "port": {"type": "INTEGER", "description": "Port number (default: 8766)"},
        },
        "required": ["action"]
    }
})

TOOL_DECLARATIONS.append({
    "name": "bluetooth_devices",
    "description": "Lists paired Bluetooth devices, discovers nearby devices, connects or disconnects a Bluetooth device by MAC address.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "list | discover | connect | disconnect"},
            "address": {"type": "STRING", "description": "MAC address of the Bluetooth device (for connect/disconnect)"},
        },
        "required": ["action"]
    }
})

TOOL_DECLARATIONS.append({
    "name": "export_chat",
    "description": "Exports the current conversation to a file in txt, markdown, or HTML format.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "export"},
            "format": {"type": "STRING", "description": "txt | md | html (default: md)"},
            "path": {"type": "STRING", "description": "Output file path (optional, auto-named if omitted)"},
        },
        "required": ["action"]
    }
})

TOOL_DECLARATIONS.append({
    "name": "math_solver",
    "description": "Solves math problems: arithmetic, algebra, calculus (derivatives/integrals), simplification, factoring, expansion, and limits. Uses sympy if available.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "solve | simplify | expand | factor | differentiate | integrate | limit"},
            "expression": {"type": "STRING", "description": "Mathematical expression to evaluate or manipulate"},
        },
        "required": ["action", "expression"]
    }
})

TOOL_DECLARATIONS.append({
    "name": "notes_app",
    "description": "Creates, searches, and lists notes in Obsidian vaults or Notion workspaces. Configure first with configure action.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "obsidian_configure | obsidian_create | obsidian_list | obsidian_search | notion_configure | notion_create | notion_query"},
            "vault_path": {"type": "STRING", "description": "Path to Obsidian vault (for obsidian_configure)"},
            "title": {"type": "STRING", "description": "Note title (for obsidian_create / notion_create)"},
            "content": {"type": "STRING", "description": "Note content (for obsidian_create / notion_create)"},
            "folder": {"type": "STRING", "description": "Subfolder in vault (for obsidian_create / obsidian_list)"},
            "query": {"type": "STRING", "description": "Search text (for obsidian_search)"},
            "token": {"type": "STRING", "description": "Notion API integration token (for notion_configure)"},
            "parent_page_id": {"type": "STRING", "description": "Notion parent page ID (for notion_create)"},
            "database_id": {"type": "STRING", "description": "Notion database ID (for notion_query)"},
        },
        "required": ["action"]
    }
})

TOOL_DECLARATIONS.append({
    "name": "workspace",
    "description": "Manage workspace profiles: launch a saved workspace (apps + settings), save current state as a profile, or list available profiles.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "list | launch | save"},
            "name": {"type": "STRING", "description": "Workspace name (for launch/save)"},
        },
        "required": ["action"]
    }
})

try:
    from plugin_loader import get_plugin_tool_declarations
    _plugin_decls = get_plugin_tool_declarations()
    if _plugin_decls:
        TOOL_DECLARATIONS.extend(_plugin_decls)
except Exception:
    pass
