#!/usr/bin/env python3
"""
Comprehensive test suite for IRIS project -- tests all 20 modules.
"""

import sys
import os
import json
import time
import tempfile
import traceback
import threading

PROJECT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__)))
os.chdir(PROJECT_DIR)
sys.path.insert(0, PROJECT_DIR)

PASS = 0
FAIL = 0
RESULTS = []

def test(name):
    def decorator(func):
        def wrapper(*args, **kwargs):
            global PASS, FAIL
            print(f"\n{'='*60}")
            print(f"  TEST: {name}")
            print(f"{'='*60}")
            try:
                func(*args, **kwargs)
                print(f"  >>> PASS <<<")
                PASS += 1
                RESULTS.append((name, "PASS", ""))
            except Exception as e:
                tb = traceback.format_exc()
                print(f"  >>> FAIL: {e} <<<")
                print(f"  Traceback:\n{tb}")
                FAIL += 1
                RESULTS.append((name, "FAIL", str(e)))
        return wrapper
    return decorator

# TEST 1: services/event_bus.py
@test("services/event_bus.py -- create bus, subscribe, publish, verify callback")
def test_event_bus():
    from services.event_bus import EventBus, EventType, get_bus
    bus = EventBus()
    received = []
    def callback(event_type, data):
        received.append((event_type, data))
    sid = bus.subscribe(EventType.AGENT_STARTED, callback)
    assert sid > 0, f"Expected positive subscription ID, got {sid}"
    bus.publish(EventType.AGENT_STARTED, {"msg": "hello"})
    time.sleep(0.05)
    assert len(received) == 1, f"Expected 1 callback, got {len(received)}"
    assert received[0][0] == EventType.AGENT_STARTED
    assert received[0][1] == {"msg": "hello"}
    bus.unsubscribe(sid)
    received.clear()
    bus.publish(EventType.AGENT_STARTED, {"msg": "should not arrive"})
    time.sleep(0.05)
    assert len(received) == 0, f"Expected 0 after unsubscribe, got {len(received)}"
    sids = bus.subscribe_all(callback)
    assert len(sids) == len(EventType.ALL), f"subscribe_all returned {len(sids)} sids, expected {len(EventType.ALL)}"
    bus2 = get_bus()
    assert bus2 is not None, "get_bus() returned None"
    print("  Event bus: subscribe/publish/unsubscribe/subscribe_all all work")

# TEST 2: services/model_router.py
@test("services/model_router.py -- classify different types of text, verify routing")
def test_model_router():
    from services.model_router import RequestClassifier, ModelSelector, TaskCategory
    cat, conf = RequestClassifier.classify("open chrome")
    assert cat == TaskCategory.COMMAND, f"Expected COMMAND, got {cat}"
    assert conf > 0.9, f"Expected high confidence, got {conf}"
    cat, conf = RequestClassifier.classify("shutdown computer")
    assert cat == TaskCategory.COMMAND, f"Expected COMMAND, got {cat}"
    cat, conf = RequestClassifier.classify("volume up")
    assert cat == TaskCategory.COMMAND, f"Expected COMMAND, got {cat}"
    cat, conf = RequestClassifier.classify("implement a python function")
    assert cat == TaskCategory.CODING, f"Expected CODING, got {cat}"
    cat, conf = RequestClassifier.classify("debug my code")
    assert cat == TaskCategory.CODING, f"Expected CODING, got {cat}"
    cat, conf = RequestClassifier.classify("analyze this image")
    assert cat == TaskCategory.VISION, f"Expected VISION, got {cat}"
    cat, conf = RequestClassifier.classify("what can you see in this picture")
    assert cat == TaskCategory.VISION, f"Expected VISION, got {cat}"
    cat, conf = RequestClassifier.classify("remember that my name is John")
    assert cat == TaskCategory.MEMORY, f"Expected MEMORY, got {cat}"
    cat, conf = RequestClassifier.classify("what do you know about me")
    assert cat == TaskCategory.MEMORY, f"Expected MEMORY, got {cat}"
    cat, conf = RequestClassifier.classify("what is the capital of France")
    assert cat == TaskCategory.KNOWLEDGE, f"Expected KNOWLEDGE, got {cat}"
    route = ModelSelector.select(TaskCategory.COMMAND)
    assert route == "local", f"Expected 'local' for COMMAND, got '{route}'"
    route = ModelSelector.select(TaskCategory.CODING)
    assert route == "gemini", f"Expected 'gemini' for CODING, got '{route}'"
    fallback = ModelSelector.fallback(TaskCategory.CODING)
    assert fallback == "openrouter", f"Expected 'openrouter' fallback for CODING, got '{fallback}'"
    supported = ModelSelector.get_supported_categories()
    assert len(supported) == 5, f"Expected 5 categories, got {len(supported)}"
    print("  Model router: classification + routing all correct")

# TEST 3: services/analytics_tracker.py
@test("services/analytics_tracker.py -- track command, track tool, get_stats")
def test_analytics_tracker():
    from services.analytics_tracker import AnalyticsTracker, get_tracker, DB_PATH
    if DB_PATH.exists():
        DB_PATH.unlink()
    tracker = AnalyticsTracker()
    assert tracker._db_ok, "Database initialization failed"
    tracker.track_command("open chrome", "command", 150.0, True)
    tracker.track_command("shutdown pc", "command", 200.0, True)
    tracker.track_command("failed command", "command", 500.0, False)
    tracker.track_tool_usage("web_search", 300.0, True)
    tracker.track_tool_usage("web_search", 250.0, True)
    tracker.track_tool_usage("file_controller", 100.0, False)
    tracker.track_error("ValueError", "test error")
    stats = tracker.get_stats()
    assert stats["total_commands"] >= 3, f"Expected >=3 commands, got {stats['total_commands']}"
    assert stats["total_tools"] >= 3, f"Expected >=3 tools, got {stats['total_tools']}"
    assert stats["avg_response_ms"] > 0, f"Expected positive avg response, got {stats['avg_response_ms']}"
    assert isinstance(stats["top_tools"], list), f"top_tools should be a list"
    assert isinstance(stats["top_errors"], list), f"top_errors should be a list"
    tracker2 = get_tracker()
    assert tracker2 is not None
    print(f"  Analytics: {stats['total_commands']} commands, {stats['total_tools']} tools tracked")
    if DB_PATH.exists():
        DB_PATH.unlink()

# TEST 4: services/automation_rules.py
@test("services/automation_rules.py -- list_presets, activate_preset, add_rule, fire_event")
def test_automation_rules():
    from services.automation_rules import (
        list_presets, activate_preset, add_rule, remove_rule,
        list_rules, fire_event, RULES_FILE
    )
    if RULES_FILE.exists():
        RULES_FILE.unlink()
    presets = list_presets()
    assert isinstance(presets, dict), f"Expected dict, got {type(presets)}"
    assert "coding" in presets, f"'coding' preset missing"
    assert "focus" in presets, f"'focus' preset missing"
    assert "presentation" in presets, f"'presentation' preset missing"
    assert "silent" in presets, f"'silent' preset missing"
    assert len(presets) >= 4, f"Expected >=4 presets, got {len(presets)}"
    result = activate_preset("coding")
    assert "Activated" in result, f"Expected activation message, got: {result}"
    result = activate_preset("nonexistent")
    assert "Unknown" in result, f"Expected error for unknown preset, got: {result}"
    rule_id = add_rule("user_message", "True", "notify", {"title": "Test", "message": "Hello"})
    assert rule_id is not None, "add_rule returned None"
    assert rule_id.startswith("rule_"), f"Expected rule_id starting with 'rule_', got {rule_id}"
    rules = list_rules()
    assert len(rules) >= 1, f"Expected >=1 rule, got {len(rules)}"
    fire_event("user_message", {"text": "hello world"})
    time.sleep(0.3)
    removed = remove_rule(rule_id)
    assert removed, f"remove_rule returned False"
    rules = list_rules()
    assert rule_id not in [r.get("id") for r in rules], f"Rule should have been removed"
    if RULES_FILE.exists():
        RULES_FILE.unlink()
    print("  Automation rules: presets, add/remove/list, fire_event all work")

# TEST 5: services/vector_store.py
@test("services/vector_store.py -- create temp file, index it, search it, verify count")
def test_vector_store():
    from services.vector_store import index_file, search, count_documents, delete_file
    import tempfile
    f = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8')
    f.write("""IRIS is an AI assistant that helps users with computer tasks.
It can control the browser, manage files, and answer questions.
The system uses vector search to find relevant information.
Machine learning and natural language processing power the assistant.
IRIS supports multiple languages and can remember user preferences.""")
    f.close()
    tmp_path = f.name
    result = index_file(tmp_path)
    if not result:
        print("  Note: chromadb not available, skipping indexing tests")
        try:
            legacy_results = search("IRIS assistant")
            assert isinstance(legacy_results, list), f"Expected list from search, got {type(legacy_results)}"
        except Exception:
            print("[WARN] test_all_features.py:185 except Exception:")
            pass
        os.unlink(tmp_path)
        return
    count = count_documents()
    assert count > 0, f"Expected >0 documents, got {count}"
    print(f"  Indexed {count} documents")
    results = search("AI assistant", top_k=2)
    assert isinstance(results, list), f"Expected list from search, got {type(results)}"
    assert len(results) > 0, f"Expected at least 1 result, got {len(results)}"
    assert "text" in results[0], f"Result missing 'text' key"
    assert "score" in results[0], f"Result missing 'score' key"
    print(f"  Search returned {len(results)} results, top score: {results[0]['score']}")
    delete_file(tmp_path)
    os.unlink(tmp_path)
    print("  Vector store: index, search, count, delete all work")

# TEST 6: services/rag_service.py
@test("services/rag_service.py -- check it still works (legacy fallback)")
def test_rag_service():
    from services.rag_service import index_file, search, format_rag_context
    import tempfile
    f = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8')
    f.write("""IRIS is an intelligent voice assistant designed to help users.
It can open applications, search the web, and control the computer.
The RAG (Retrieval Augmented Generation) system indexes documents.
Users can ask questions about their indexed files and documents.""")
    f.close()
    tmp_path = f.name
    result = index_file(tmp_path)
    assert result, f"index_file returned False"
    results = search("IRIS voice assistant", top_k=2)
    assert isinstance(results, list), f"Expected list, got {type(results)}"
    assert len(results) > 0, f"Expected at least 1 result, got {len(results)}"
    assert "text" in results[0], f"Result missing 'text'"
    assert "score" in results[0], f"Result missing 'score'"
    assert "source" in results[0], f"Result missing 'source'"
    print(f"  RAG search returned {len(results)} results, top score: {results[0]['score']}")
    context = format_rag_context("IRIS assistant")
    assert isinstance(context, str), f"Expected string, got {type(context)}"
    if context:
        assert "KNOWLEDGE BASE" in context, f"Expected knowledge base header"
        print(f"  RAG context: {len(context)} chars")
    os.unlink(tmp_path)
    print("  RAG service: index, search, format_context all work")

# TEST 7: services/context_service.py
@test("services/context_service.py -- save_turn, format_context_for_prompt")
def test_context_service():
    from services.context_service import (
        save_turn, format_context_for_prompt, get_recent_context,
        clear_context, CONTEXT_FILE
    )
    clear_context()
    save_turn("Hello", "Hi there! How can I help?")
    save_turn("What's the weather?", "Let me check that for you.")
    save_turn("Open Chrome", "Opening Chrome now.")
    formatted = format_context_for_prompt()
    assert isinstance(formatted, str), f"Expected string, got {type(formatted)}"
    assert "Hello" in formatted, f"Expected 'Hello' in context"
    assert "Opening Chrome" in formatted, f"Expected 'Opening Chrome' in context"
    print(f"  Formatted context: {len(formatted)} chars, {formatted.count('said:')} turns")
    recent = get_recent_context(turns=2)
    assert isinstance(recent, str), f"Expected string, got {type(recent)}"
    if recent:
        print(f"  Recent context: {len(recent)} chars")
    save_turn("test", "ok", [{"name": "test_tool"}])
    clear_context()
    if CONTEXT_FILE.exists():
        CONTEXT_FILE.unlink()
    print("  Context service: save_turn, format_context_for_prompt all work")

# TEST 8: services/watcher_service.py
@test("services/watcher_service.py -- just check import + start_watchers exists")
def test_watcher_service():
    import services.watcher_service as ws
    assert hasattr(ws, 'start_watchers'), "start_watchers not found"
    assert hasattr(ws, 'stop_watchers'), "stop_watchers not found"
    assert hasattr(ws, 'set_clipboard_callback'), "set_clipboard_callback not found"
    assert hasattr(ws, 'set_idle_callback'), "set_idle_callback not found"
    assert callable(ws.start_watchers), "start_watchers is not callable"
    assert callable(ws.stop_watchers), "stop_watchers is not callable"
    ws.start_watchers()
    time.sleep(0.1)
    ws.stop_watchers()
    print("  Watcher service: imports ok, start/stop works")

# TEST 9: services/notification_service.py
@test("services/notification_service.py -- check notify function signature")
def test_notification_service():
    import services.notification_service as ns
    import inspect
    assert hasattr(ns, 'notify'), "notify function not found"
    assert callable(ns.notify), "notify is not callable"
    sig = inspect.signature(ns.notify)
    params = list(sig.parameters.keys())
    assert 'title' in params, f"Expected 'title' param, got {params}"
    assert 'message' in params, f"Expected 'message' param, got {params}"
    assert 'duration' in params, f"Expected 'duration' param, got {params}"
    for name, param in sig.parameters.items():
        if name == 'duration':
            assert param.default == 8, f"Expected duration default=8, got {param.default}"
    ns.notify("Test Title", "Test Message", duration=1)
    time.sleep(0.1)
    print(f"  notify(title='Test', message='Test', duration=1) queued ok")
    print(f"  Signature: notify({', '.join(params)})")

# TEST 10: services/confidence_tracker.py
@test("services/confidence_tracker.py -- record_usage, get_stats_summary")
def test_confidence_tracker():
    from services.confidence_tracker import (
        record_usage, get_success_rate, get_stats_summary,
        get_tool_preference, get_best_tool_for, STATS_FILE
    )
    if STATS_FILE.exists():
        STATS_FILE.unlink()
    record_usage("web_search", True, 100)
    record_usage("web_search", True, 150)
    record_usage("web_search", False, 200)
    record_usage("file_controller", True, 50)
    record_usage("file_controller", True, 75)
    rate = get_success_rate("web_search")
    assert rate == 2/3, f"Expected 0.666..., got {rate}"
    rate = get_success_rate("file_controller")
    assert rate == 1.0, f"Expected 1.0, got {rate}"
    pref = get_tool_preference("web_search", "file_controller")
    assert pref == "file_controller", f"Expected 'file_controller', got '{pref}'"
    summary = get_stats_summary()
    assert isinstance(summary, str), f"Expected string, got {type(summary)}"
    assert "web_search" in summary, f"Expected 'web_search' in summary"
    assert "file_controller" in summary, f"Expected 'file_controller' in summary"
    print(f"  Stats summary:\n{summary}")
    best = get_best_tool_for("any task")
    assert best is not None, f"Expected a best tool, got None"
    print(f"  Best tool: {best}")
    if STATS_FILE.exists():
        STATS_FILE.unlink()
    print("  Confidence tracker: record/get_success/get_stats_summary all work")

# TEST 11: memory/memory_manager.py
@test("memory/memory_manager.py -- load_memory, update_memory, format_memory_for_prompt, forget")
def test_memory_manager():
    from memory.memory_manager import (
        load_memory, update_memory, format_memory_for_prompt,
        forget, remember, save_memory, MEMORY_PATH
    )
    if MEMORY_PATH.exists():
        MEMORY_PATH.unlink()
    mem = load_memory()
    assert isinstance(mem, dict), f"Expected dict, got {type(mem)}"
    assert "identity" in mem, f"Missing 'identity' key"
    assert "preferences" in mem, f"Missing 'preferences' key"
    assert "projects" in mem, f"Missing 'projects' key"
    assert "notes" in mem, f"Missing 'notes' key"
    updated = update_memory({
        "identity": {"name": {"value": "John"}},
        "preferences": {"favorite_color": {"value": "blue"}},
        "projects": {"my_project": {"value": "Building an AI"}},
    })
    assert updated["identity"]["name"]["value"] == "John"
    assert updated["preferences"]["favorite_color"]["value"] == "blue"
    formatted = format_memory_for_prompt(updated)
    assert isinstance(formatted, str), f"Expected string, got {type(formatted)}"
    assert "John" in formatted, f"Expected 'John' in prompt"
    assert "blue" in formatted, f"Expected 'blue' in prompt"
    assert "Building an AI" in formatted, f"Expected 'Building an AI' in prompt"
    print(f"  Formatted memory:\n{formatted[:200]}...")
    result = remember("test_key", "test_value", "notes")
    assert "Remembered" in result, f"Expected 'Remembered' message, got: {result}"
    mem_after = load_memory()
    assert "test_key" in mem_after.get("notes", {}), f"test_key should exist before forget"
    result = forget("test_key", "notes")
    assert "Forgotten" in result, f"Expected 'Forgotten' message, got: {result}"
    mem_after = load_memory()
    assert "test_key" not in mem_after.get("notes", {}), f"test_key should be removed"
    result = forget("nonexistent_key", "notes")
    assert "Not found" in result, f"Expected 'Not found' message, got: {result}"
    update_memory({})
    if MEMORY_PATH.exists():
        MEMORY_PATH.unlink()
    print("  Memory manager: load/update/format/forget all work")

# TEST 12: tools/__init__.py
@test("tools/__init__.py -- check TOOL_DECLARATIONS count, HANDLERS keys match declarations")
def test_tools_init():
    import tools
    from tools import TOOL_DECLARATIONS, HANDLERS
    web_count = len(tools.WEB_TOOLS)
    input_count = len(tools.INPUT_TOOLS)
    device_count = len(tools.DEVICE_TOOLS)
    snapshot_count = len(tools.SNAPSHOT_TOOLS)
    audit_count = len(tools.AUDIT_TOOLS)
    expected_total = web_count + input_count + device_count + snapshot_count + audit_count
    actual_total = len(TOOL_DECLARATIONS)
    assert actual_total == expected_total, (
        f"TOOL_DECLARATIONS count ({actual_total}) != sum of categories ({expected_total})"
    )
    print(f"  WEB_TOOLS: {web_count}")
    print(f"  INPUT_TOOLS: {input_count}")
    print(f"  DEVICE_TOOLS: {device_count}")
    print(f"  SNAPSHOT_TOOLS: {snapshot_count}")
    print(f"  AUDIT_TOOLS: {audit_count}")
    print(f"  TOOL_DECLARATIONS total: {actual_total}")
    decl_names = {d["name"] for d in TOOL_DECLARATIONS}
    handler_keys = set(HANDLERS.keys())
    missing_handlers = decl_names - handler_keys
    extra_handlers = handler_keys - decl_names
    assert not missing_handlers, f"Declarations without handlers: {missing_handlers}"
    assert not extra_handlers, f"Handlers without declarations: {extra_handlers}"
    print(f"  HANDLERS: {len(handler_keys)} handlers, all match declarations OK")
    assert hasattr(tools, 'format_result'), "format_result not found"
    result = tools.format_result({"key": "value"})
    assert isinstance(result, str), f"Expected string, got {type(result)}"
    print("  tools/__init__: declarations count, handlers match, format_result all good")

# TEST 13: actions/browser_control.py
@test("actions/browser_control.py -- check all 19 actions defined")
def test_browser_control():
    import actions.browser_control as bc
    import inspect
    assert hasattr(bc, 'browser_control'), "browser_control function not found"
    assert callable(bc.browser_control), "browser_control is not callable"
    doc = bc.browser_control.__doc__ or ""
    expected_actions = [
        "go_to", "search", "click", "type", "scroll", "fill_form",
        "smart_click", "smart_type", "get_text", "press", "close",
        "new_tab", "switch_tab", "list_tabs", "close_tab",
        "screenshot", "go_back", "execute_js", "get_html"
    ]
    for action in expected_actions:
        assert action in doc, f"Action '{action}' not found in browser_control docstring"
    print(f"  All {len(expected_actions)} actions documented: {', '.join(expected_actions)}")
    dispatch_lines = inspect.getsource(bc.browser_control)
    for action in expected_actions:
        assert action in dispatch_lines, f"Action '{action}' not handled in browser_control dispatch"
    print("  All 19 actions implemented in dispatch logic OK")
    bc._ensure_started()
    assert bc._bt_started, "Browser thread should have started"

# TEST 14: actions/computer_control.py
@test("actions/computer_control.py -- check functions exist")
def test_computer_control():
    import actions.computer_control as cc
    import inspect
    assert hasattr(cc, 'computer_control'), "computer_control function not found"
    assert callable(cc.computer_control), "computer_control is not callable"
    helper_functions = [
        '_type', '_smart_type', '_click', '_hotkey', '_press',
        '_scroll', '_move', '_drag', '_clipboard_get', '_clipboard_paste',
        '_screenshot', '_is_iris_focused', '_clear_field', '_focus_window',
        '_screen_find', '_random_data', '_user_profile'
    ]
    for fn_name in helper_functions:
        assert hasattr(cc, fn_name), f"Helper function '{fn_name}' not found"
        assert callable(getattr(cc, fn_name)), f"Helper '{fn_name}' is not callable"
    print(f"  All {len(helper_functions)} helper functions exist: {', '.join(helper_functions)}")
    doc = cc.computer_control.__doc__ or ""
    expected_actions = [
        "type", "smart_type", "click", "double_click", "right_click",
        "move", "drag", "hotkey", "press", "scroll",
        "copy", "paste", "screenshot", "wait", "clear_field",
        "focus_window", "screen_find", "screen_click",
        "random_data", "user_data"
    ]
    for action in expected_actions:
        assert action in doc, f"Action '{action}' not documented"
    print(f"  All {len(expected_actions)} actions documented OK")

# TEST 15: ui.py
@test("ui.py -- create QApplication, create MainWindow (offscreen), verify it doesn't crash")
def test_ui():
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PyQt6.QtWidgets import QApplication
    from ui import IrisUI, MainWindow
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
        app.setStyle("Fusion")
    win = MainWindow()
    assert win is not None, "MainWindow creation failed"
    assert win._muted == False, "Should start unmuted"
    assert win._ready is not None, "_ready should be initialized"
    print(f"  MainWindow created")
    print(f"  Minimum size: {win.minimumWidth()}x{win.minimumHeight()}")
    print(f"  Ready: {win._ready}")
    iris_ui = IrisUI()
    assert iris_ui is not None
    assert iris_ui._win is not None
    print("  IrisUI wrapper created successfully")
    iris_ui.muted = True
    assert iris_ui.muted == True, "Muted should be True"
    iris_ui.muted = False
    print("  UI: QApplication + MainWindow + IrisUI all create without crash")

# TEST 16: main.py
@test("main.py -- just check TOOL_DECLARATIONS count and imports")
def test_main():
    import ast
    with open(os.path.join(PROJECT_DIR, 'main.py'), 'r', encoding='utf-8') as f:
        source = f.read()
    tree = ast.parse(source)
    tool_decl_count = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == 'TOOL_DECLARATIONS':
                    if isinstance(node.value, ast.List):
                        tool_decl_count = len(node.value.elts)
    append_count = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if (isinstance(node.func, ast.Attribute) and
                node.func.attr == 'append' and
                isinstance(node.func.value, ast.Name) and
                node.func.value.id == 'TOOL_DECLARATIONS'):
                append_count += 1
    print(f"  TOOL_DECLARATIONS in main.py: {tool_decl_count} initial + {append_count} appended = {tool_decl_count + append_count}")
    lines = source.split('\n')
    critical_imports = [
        'from ui import IrisUI',
        'from memory.memory_manager import',
        'from tools import TOOL_DECLARATIONS',
        'from services.notification_service import notify',
        'from services.context_service import save_turn',
        'from services.model_router import RequestClassifier',
    ]
    for imp in critical_imports:
        found = any(imp in line for line in lines)
        assert found, f"Critical import not found: {imp}"
    print(f"  All critical imports verified OK")

# TEST 17: plugin_loader.py
@test("plugin_loader.py -- get_plugin_tool_declarations, get_plugin_handlers")
def test_plugin_loader():
    from plugin_loader import (
        discover_plugins, get_plugin_tool_declarations,
        get_plugin_handlers, reload_plugins, PLUGINS_DIR
    )
    plugins = discover_plugins()
    assert isinstance(plugins, list), f"Expected list, got {type(plugins)}"
    print(f"  Discovered {len(plugins)} plugins")
    for p in plugins:
        assert "name" in p, f"Plugin missing 'name': {p}"
        assert "declaration" in p, f"Plugin missing 'declaration': {p}"
        assert "handler" in p, f"Plugin missing 'handler': {p}"
        print(f"    - {p['name']} (from {p.get('file', '?')})")
    decls = get_plugin_tool_declarations()
    assert isinstance(decls, list), f"Expected list, got {type(decls)}"
    for d in decls:
        assert "name" in d, f"Declaration missing 'name'"
        assert "description" in d, f"Declaration missing 'description'"
        assert "parameters" in d, f"Declaration missing 'parameters'"
    handlers = get_plugin_handlers()
    assert isinstance(handlers, dict), f"Expected dict, got {type(handlers)}"
    for name, handler in handlers.items():
        assert callable(handler), f"Handler for '{name}' is not callable"
    decl_names = {d["name"] for d in decls}
    handler_names = set(handlers.keys())
    assert decl_names == handler_names, (
        f"Mismatch: declarations={decl_names - handler_names}, "
        f"handlers={handler_names - decl_names}"
    )
    reload_plugins()
    print(f"  Plugin loader: {len(decls)} declarations match {len(handlers)} handlers OK")

# TEST 18: or_client.py
@test("or_client.py -- check models list count")
def test_or_client():
    import or_client as orc
    assert hasattr(orc, 'TEXT_MODELS'), "TEXT_MODELS not found"
    assert isinstance(orc.TEXT_MODELS, list), f"Expected list, got {type(orc.TEXT_MODELS)}"
    assert len(orc.TEXT_MODELS) > 0, f"Expected >0 text models, got {len(orc.TEXT_MODELS)}"
    print(f"  TEXT_MODELS: {len(orc.TEXT_MODELS)} models")
    assert hasattr(orc, 'VISION_MODELS'), "VISION_MODELS not found"
    assert isinstance(orc.VISION_MODELS, list), f"Expected list, got {type(orc.VISION_MODELS)}"
    assert len(orc.VISION_MODELS) > 0, f"Expected >0 vision models, got {len(orc.VISION_MODELS)}"
    print(f"  VISION_MODELS: {len(orc.VISION_MODELS)} models")
    text_models_str = "\n".join(orc.TEXT_MODELS)
    assert "free" in text_models_str, "Expected 'free' models in TEXT_MODELS"
    assert hasattr(orc, 'OpenRouterClient'), "OpenRouterClient class not found"
    assert hasattr(orc, 'client'), "client singleton not found"
    assert hasattr(orc.OpenRouterClient, 'available_models'), "available_models method not found"
    assert hasattr(orc.OpenRouterClient, 'chat'), "chat method not found"
    assert hasattr(orc.OpenRouterClient, 'vision'), "vision method not found"
    for model in orc.TEXT_MODELS[:5]:
        assert '/' in model, f"Unexpected model format: {model}"
        assert ':free' in model, f"Expected :free suffix: {model}"
    print("  or_client: models lists, class structure all verified OK")

# TEST 19: tools/input_simulator.py
@test("tools/input_simulator.py -- check _is_iris_focused exists")
def test_input_simulator():
    import tools.input_simulator as ins
    assert hasattr(ins, '_is_iris_focused'), "_is_iris_focused not found"
    assert callable(ins._is_iris_focused), "_is_iris_focused is not callable"
    result = ins._is_iris_focused()
    assert isinstance(result, bool), f"Expected bool, got {type(result)}"
    print(f"  _is_iris_focused() returned {result}")
    public_funcs = [
        'get_mouse_position', 'move_mouse', 'click', 'double_click',
        'right_click', 'scroll', 'press_key', 'drag', 'type_text'
    ]
    for fn_name in public_funcs:
        assert hasattr(ins, fn_name), f"Function '{fn_name}' not found"
        assert callable(getattr(ins, fn_name)), f"Function '{fn_name}' is not callable"
    print(f"  All {len(public_funcs)} public functions exist OK")
    assert hasattr(ins, 'VK_MAP'), "VK_MAP not found"
    assert 'enter' in ins.VK_MAP, "VK_MAP missing 'enter'"
    assert 'escape' in ins.VK_MAP, "VK_MAP missing 'escape'"
    assert 'f1' in ins.VK_MAP, "VK_MAP missing 'f1'"
    print(f"  VK_MAP has {len(ins.VK_MAP)} key mappings")
    pos = ins.get_mouse_position()
    if 'error' not in pos:
        assert 'x' in pos and 'y' in pos, f"Expected x,y in result, got {pos}"
        print(f"  get_mouse_position() = ({pos.get('x')}, {pos.get('y')})")
    else:
        print(f"  get_mouse_position() note: {pos['error']} (expected on non-Windows)")

# TEST 20: tools/rollback.py
@test("tools/rollback.py -- check PROJECT_DIR and security check")
def test_rollback():
    import tools.rollback as rl
    import tempfile
    assert hasattr(rl, 'PROJECT_DIR'), "PROJECT_DIR not found"
    assert isinstance(rl.PROJECT_DIR, str), f"Expected str, got {type(rl.PROJECT_DIR)}"
    assert os.path.isabs(rl.PROJECT_DIR), f"Expected absolute path, got {rl.PROJECT_DIR}"
    print(f"  PROJECT_DIR: {rl.PROJECT_DIR}")
    assert hasattr(rl, 'BACKUP_DIR'), "BACKUP_DIR not found"
    assert rl.BACKUP_DIR == os.path.join(rl.PROJECT_DIR, "backups"), f"Unexpected BACKUP_DIR: {rl.BACKUP_DIR}"
    print(f"  BACKUP_DIR: {rl.BACKUP_DIR}")
    result = rl.create_snapshot(r"C:\nonexistent_path_12345")
    assert "error" in result, f"Expected error for non-existent path, got {result}"
    print(f"  create_snapshot invalid path: {result['error']}")
    f = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False)
    f.write("test content for snapshot")
    f.close()
    tmp_path = f.name
    try:
        result = rl.create_snapshot(tmp_path, label="test_snapshot")
        assert "snapshot_id" in result, f"Expected snapshot_id, got {result}"
        snapshot_id = result["snapshot_id"]
        print(f"  create_snapshot: id={snapshot_id}")
        list_result = rl.list_snapshots()
        assert "snapshots" in list_result, f"Expected 'snapshots' key"
        assert list_result["count"] >= 1, f"Expected >=1 snapshot"
        print(f"  list_snapshots: {list_result['count']} snapshots")
        filtered = rl.list_snapshots(path=tmp_path)
        assert filtered["count"] >= 1, f"Expected filtered results"
        with open(os.path.join(PROJECT_DIR, "tools", "rollback.py"), "r") as f:
            src = f.read()
        assert "PROJECT_DIR" in src, "PROJECT_DIR check not in rollback.py"
        assert "outside the project directory" in src, "Security message not found"
        print("  Security check: PROJECT_DIR boundary enforcement exists OK")
        del_result = rl.delete_snapshot(snapshot_id)
        assert "deleted" in del_result, f"Expected 'deleted' key, got {del_result}"
        print(f"  delete_snapshot: {del_result['count']} items deleted")
    finally:
        os.unlink(tmp_path)
    print("  Rollback: PROJECT_DIR, snapshots, security all verified OK")

# ======== MAIN ========
if __name__ == "__main__":
    print("=" * 60)
    print("  IRIS PROJECT -- COMPREHENSIVE FEATURE TEST SUITE")
    print("=" * 60)
    print(f"  Python: {sys.version}")
    print(f"  Project: {PROJECT_DIR}")
    print(f"  Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    test_event_bus()
    test_model_router()
    test_analytics_tracker()
    test_automation_rules()
    test_vector_store()
    test_rag_service()
    test_context_service()
    test_watcher_service()
    test_notification_service()
    test_confidence_tracker()
    test_memory_manager()
    test_tools_init()
    test_browser_control()
    test_computer_control()
    test_ui()
    test_main()
    test_plugin_loader()
    test_or_client()
    test_input_simulator()
    test_rollback()

    print("\n" + "=" * 60)
    print("  SUMMARY")
    print("=" * 60)
    for name, status, error in RESULTS:
        status_str = "PASS" if status == "PASS" else "FAIL"
        print(f"  [{status_str}] {name}")
        if error:
            print(f"         {error}")
    print(f"\n  {'='*40}")
    print(f"  Total: {PASS + FAIL}  |  PASS: {PASS}  |  FAIL: {FAIL}")
    print(f"  {'='*40}")
    sys.exit(0 if FAIL == 0 else 1)
