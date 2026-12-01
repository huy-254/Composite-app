"""Safe evaluation of numeric expressions typed by the user, e.g. '2*pi/180' or '300/(1810*0.63)'."""
import ast
import math
import operator

_BIN_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
            ast.Div: operator.truediv, ast.Pow: operator.pow}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_NAMES = {"pi": math.pi, "e": math.e}
_FUNCS = {"sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
          "exp": math.exp, "log": math.log, "deg2rad": math.radians}

EXPR_ERRORS = (ValueError, SyntaxError, ZeroDivisionError, OverflowError, TypeError)


def eval_expr(text):
    """Return the value of a numeric expression as float; raise ValueError if it is not one."""
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name) and node.id in _NAMES:
            return _NAMES[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            return _BIN_OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _UNARY_OPS[type(node.op)](ev(node.operand))
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in _FUNCS and len(node.args) == 1 and not node.keywords):
            return _FUNCS[node.func.id](ev(node.args[0]))
        raise ValueError("unsupported expression")

    value = ev(ast.parse(str(text).strip().replace("^", "**"), mode="eval"))
    if not math.isfinite(value):
        raise ValueError("not a finite number")
    return value


def try_eval(text):
    """Return the value of an expression, or None if it is empty or invalid."""
    if text is None or not str(text).strip():
        return None
    try:
        return eval_expr(text)
    except EXPR_ERRORS:
        return None
