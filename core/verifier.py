import logging

logger = logging.getLogger(__name__)

_verifiers = {}


def register(tool_name: str, verify_fn: callable):
    _verifiers[tool_name] = verify_fn


def can_verify(tool_name: str) -> bool:
    return tool_name in _verifiers


def verify(tool_name: str, result, args: dict) -> dict:
    fn = _verifiers.get(tool_name)
    if fn is None:
        return {"verified": True, "method": "none", "detail": "No verifier registered"}
    try:
        return fn(result, args)
    except Exception as e:
        logger.error("Verifier error for %s: %s", tool_name, e)
        return {"verified": False, "method": "error", "detail": str(e)}


def _verify_file_exists(result, args):
    import os
    path = args.get("path", "")
    if not path:
        dest = args.get("destination", "")
        name = args.get("name", "")
        path = dest or name
    exists = os.path.exists(path) if path else False
    return {
        "verified": exists,
        "method": "file_exists",
        "detail": f"{'Found' if exists else 'Not found'}: {path}" if path else "No path to verify",
    }


def _verify_file_deleted(result, args):
    import os
    path = args.get("path", "")
    gone = not os.path.exists(path) if path else False
    return {
        "verified": gone,
        "method": "file_deleted",
        "detail": f"{'Deleted' if gone else 'Still exists'}: {path}" if path else "No path to verify",
    }


def _verify_file_moved(result, args):
    import os
    dest = args.get("destination", "")
    exists = os.path.exists(dest) if dest else False
    return {
        "verified": exists,
        "method": "file_moved",
        "detail": f"{'Found at' if exists else 'Not found at'}: {dest}" if dest else "No destination to verify",
    }


def _verify_email_sent(result, args):
    success = result and "sent" in str(result).lower()
    return {
        "verified": success,
        "method": "email_sent",
        "detail": f"Email {'sent' if success else 'may have failed'} to {args.get('to', 'unknown')}",
    }


register("file_controller", _verify_file_exists)
register("send_email", _verify_email_sent)
