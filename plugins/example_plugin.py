TOOL_NAME = "say_hello"
TOOL_DESCRIPTION = "A simple greeting tool -- says hello to the user."
TOOL_PARAMETERS = {
    "name": {
        "type": "STRING",
        "description": "Name to greet"
    }
}
TOOL_REQUIRED = ["name"]


def handle(parameters: dict, player=None, speak=None) -> str:
    name = parameters.get("name", "Boss")
    return f"Hello, {name}! This is a plugin tool."
