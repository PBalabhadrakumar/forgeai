import ast
import csv
import datetime
import operator
from pathlib import Path

import requests


def current_date(args, ctx):
    return datetime.date.today().isoformat()


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg,
        ast.Mod: operator.mod}


def _eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("unsupported expression")


def calculator(args, ctx):
    return str(_eval(ast.parse(str(args.get("expression", "")), mode="eval").body))


def weather(args, ctx):
    city = args.get("city", "")
    g = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                     params={"name": city, "count": 1}, timeout=20).json()
    if not g.get("results"):
        return f"City not found: {city}"
    p = g["results"][0]
    w = requests.get("https://api.open-meteo.com/v1/forecast",
                     params={"latitude": p["latitude"], "longitude": p["longitude"],
                             "current_weather": "true"}, timeout=20).json()["current_weather"]
    return f"{p['name']}: {w['temperature']} C, wind {w['windspeed']} km/h"


def csv_lookup(args, ctx):
    """args: {file, column, value} -> rows whose column contains value (case-insensitive)."""
    path = Path(ctx["docs_folder"]) / args.get("file", "")
    if not path.exists():
        return f"File not found: {args.get('file')}"
    col, val = args.get("column", ""), str(args.get("value", "")).lower()
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if val in str(r.get(col, "")).lower()]
    return str(rows[:10]) if rows else "No matching rows."


REGISTRY = {
    "current_date": {"fn": current_date,
                     "description": "Returns today's date. Use only when answers depend on today's date (deadlines, notice periods)."},
    "calculator": {"fn": calculator,
                   "description": "Evaluates arithmetic like '24*1.5'. Use only when users need computed numbers (totals, discounts, conversions)."},
    "weather": {"fn": weather,
                "description": "Current weather for a city via open-meteo. Use only when the brief is about weather or conditions at a place."},
    "csv_lookup": {"fn": csv_lookup,
                   "description": "Looks up rows in a CSV file by column value. Use only when a CSV data file exists and users ask about its records."},
}

if __name__ == "__main__":
    print(current_date({}, {}), calculator({"expression": "24*1.5"}, {}))