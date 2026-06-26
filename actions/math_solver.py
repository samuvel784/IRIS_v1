import math
import re


def _safe_eval(expr: str) -> str:
    allowed = {
        "abs": abs, "round": round, "int": int, "float": float,
        "min": min, "max": max, "sum": sum,
        "pi": math.pi, "e": math.e, "tau": math.tau,
        "sin": math.sin, "cos": math.cos, "tan": math.tan,
        "asin": math.asin, "acos": math.acos, "atan": math.atan,
        "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh,
        "log": math.log, "log10": math.log10, "log2": math.log2,
        "sqrt": math.sqrt, "exp": math.exp, "pow": pow,
        "radians": math.radians, "degrees": math.degrees,
        "ceil": math.ceil, "floor": math.floor, "factorial": math.factorial,
    }
    try:
        result = eval(expr, {"__builtins__": {}}, allowed)
        if isinstance(result, float):
            return f"{result:.6g}"
        return str(result)
    except Exception as e:
        return f"Error: {e}"


def _try_sympy(expr: str, action: str) -> str:
    try:
        import sympy as sp
    except ImportError:
        return None

    # Strip trailing "=0", "= 0", or any "=value" for solve
    if action == "solve":
        eq_idx = expr.find("=")
        if eq_idx > 0:
            expr = expr[:eq_idx].strip()

    try:
        x, y, z, t = sp.symbols("x y z t")
        local_dict = {"x": x, "y": y, "z": z, "t": t}

        if action == "solve":
            eq = sp.sympify(expr, locals=local_dict)
            sol = sp.solve(eq, x)
            return f"Solutions: {sol}"

        elif action == "simplify":
            eq = sp.sympify(expr, locals=local_dict)
            result = sp.simplify(eq)
            return f"Simplified: {result}"

        elif action == "expand":
            eq = sp.sympify(expr, locals=local_dict)
            result = sp.expand(eq)
            return f"Expanded: {result}"

        elif action == "factor":
            eq = sp.sympify(expr, locals=local_dict)
            result = sp.factor(eq)
            return f"Factored: {result}"

        elif action == "differentiate":
            eq = sp.sympify(expr, locals=local_dict)
            deriv = sp.diff(eq, x)
            return f"Derivative: {deriv}"

        elif action == "integrate":
            eq = sp.sympify(expr, locals=local_dict)
            integ = sp.integrate(eq, x)
            return f"Integral: {integ} + C"

        elif action == "limit":
            parts = [p.strip() for p in expr.rsplit(",", 2)]
            eq_str = parts[0] if len(parts) > 0 else expr
            var_str = parts[1] if len(parts) > 1 else "x"
            target = parts[2] if len(parts) > 2 else "0"
            eq = sp.sympify(eq_str, locals=local_dict)
            var_sym = sp.Symbol(var_str)
            lim = sp.limit(eq, var_sym, float(target))
            return f"Limit: {lim}"

        return None
    except Exception as e:
        return f"Sympy error: {e}"


def solve(expression: str, action: str = "simplify") -> str:
    expr = expression.strip()

    if action in ("solve", "simplify", "expand", "factor", "differentiate", "integrate", "limit"):
        result = _try_sympy(expr, action)
        if result:
            return result

    if action in ("solve", "simplify"):
        has_alpha = bool(re.search(r"[a-zA-Z]", expr))
        if has_alpha:
            result = _try_sympy(expr, action)
            if result:
                return result
            return "Expression has variables but sympy is not installed. Install with: pip install sympy"

    try:
        result = _safe_eval(expr)
        return f"Result: {result}"
    except Exception as e:
        return f"Could not evaluate: {e}"


def math_solver(parameters=None, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = params.get("action", "simplify").strip().lower()
    expression = params.get("expression", "").strip()

    if not expression:
        return "No expression provided."

    return solve(expression, action)
