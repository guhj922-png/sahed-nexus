"""SAHED NEXUS website."""
import hmac
import os

from flask import Flask, jsonify, request, send_file

import app as nexus

web = Flask(__name__)
web.config["MAX_CONTENT_LENGTH"] = 200_000


@web.get("/")
def home():
    return send_file(nexus.BASE / "index.html")


@web.get("/manifest.json")
def manifest():
    return jsonify(name="SAHED NEXUS", short_name="NEXUS", start_url="/",
                   display="standalone", background_color="#0d1b2a",
                   theme_color="#0d1b2a")


@web.post("/chat")
def chat():
    password = os.getenv("APP_PASSWORD", "")
    data = request.get_json(silent=True) or {}
    if not password:
        return jsonify(error="Server e APP_PASSWORD set kora nei."), 500
    if not hmac.compare_digest(str(data.get("password", "")).encode(), password.encode()):
        return jsonify(error="Password thik hoyni."), 401
    history = data.get("history")
    if not (isinstance(history, list) and history and all(
            isinstance(m, dict) and m.get("role") in ("user", "assistant")
            and isinstance(m.get("content"), str) for m in history)):
        return jsonify(error="Message pawa jayni."), 400
    history = [{"role": m["role"], "content": m["content"]} for m in history[-19:]]
    names = nexus.available()
    if not names:
        return jsonify(error="Kono model set kora nei. .env check korun."), 500
    if data.get("all"):
        name, answer = nexus.combine(history, names)
    else:
        name, answer = nexus.first_success(
            nexus.pick(history[-1]["content"], names), history)
    if answer is None:
        return jsonify(error="Model uttor dey ni. Server log dekhun."), 502
    return jsonify(answer=answer, model=name)


if __name__ == "__main__":
    port = int(os.getenv("PORT") or os.getenv("SERVER_PORT") or 8080)
    web.run(host="0.0.0.0", port=port)
