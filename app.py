"""SAHED NEXUS - multi-AI terminal assistant."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

SYSTEM = (BASE / "prompt.txt").read_text(encoding="utf-8") + """

## RUNTIME FACTS (these override anything above)
- This app is a text chat only: no web search, voice or device control.
- If asked which underlying AI model is answering, say so truthfully.
"""


def ask_openai(model, history):
    from openai import OpenAI
    r = OpenAI().responses.create(model=model, instructions=SYSTEM, input=history)
    return r.output_text


def ask_gemini(model, history):
    from google import genai
    from google.genai import types
    contents = [
        types.Content(role="model" if m["role"] == "assistant" else "user",
                      parts=[types.Part(text=m["content"])])
        for m in history
    ]
    client = genai.Client()
    r = client.models.generate_content(
        model=model, contents=contents,
        config=types.GenerateContentConfig(system_instruction=SYSTEM))
    return r.text


def ask_claude(model, history):
    from anthropic import Anthropic
    r = Anthropic().messages.create(
        model=model, max_tokens=4096, system=SYSTEM, messages=history)
    return "".join(b.text for b in r.content if b.type == "text")


PROVIDERS = {
    "openai": (ask_openai, "OPENAI_API_KEY", "OPENAI_MODEL"),
    "gemini": (ask_gemini, "GEMINI_API_KEY", "GEMINI_MODEL"),
    "claude": (ask_claude, "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL"),
}


def available():
    """Only providers that have both a key and a model name."""
    return [n for n, (_, key, model) in PROVIDERS.items()
            if os.getenv(key) and os.getenv(model)]


def ask(name, history):
    func, _, model_var = PROVIDERS[name]
    answer = func(os.getenv(model_var), history)
    if not answer:
        raise RuntimeError("empty response")
    return answer


def pick(text, names):
    """Simple keyword routing."""
    t = text.lower()
    if any(w in t for w in ("code", "python", "bug", "error", "flutter", "কোড")):
        order = ["claude", "openai", "gemini"]
    elif any(w in t for w in ("analy", "research", "translate", "অনুবাদ")):
        order = ["gemini", "claude", "openai"]
    else:
        order = ["openai", "gemini", "claude"]
    return [n for n in order if n in names]


def first_success(order, history):
    for name in order:
        try:
            return name, ask(name, history)
        except Exception as e:
            print(f"[{name} failed: {e}]")
    return None, None


def combine(history, names):
    """Ask every model, then let one of them merge the answers."""
    drafts = []
    for name in names:
        try:
            drafts.append((name, ask(name, history)))
        except Exception as e:
            print(f"[{name} failed: {e}]")
    if len(drafts) < 2:
        return drafts[0] if drafts else (None, None)
    joined = "\n\n".join(f"--- {n} ---\n{a}" for n, a in drafts)
    question = history[-1]["content"]
    merge = history[:-1] + [{"role": "user", "content":
        f"Question:\n{question}\n\nDraft answers:\n{joined}\n\n"
        "Write one accurate final answer and point out any contradictions."}]
    name, answer = first_success([n for n, _ in drafts], merge)
    return (name, answer) if answer else drafts[0]


def main():
    names = available()
    if not names:
        print("No model configured. Add a key and model name to .env")
        return
    print(f"SAHED NEXUS online. Models: {', '.join(names)}")
    print("Commands: /all <question> (use all models), /clear, /exit")
    history = []
    while True:
        try:
            text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            continue
        if text == "/exit":
            break
        if text == "/clear":
            history.clear()
            continue
        use_all = text.startswith("/all ")
        if use_all:
            text = text[5:].strip()
        history.append({"role": "user", "content": text})
        if use_all:
            name, answer = combine(history, names)
        else:
            name, answer = first_success(pick(text, names), history)
        if answer is None:
            history.pop()
            continue
        history.append({"role": "assistant", "content": answer})
        print(f"\nNEXUS ({name}): {answer}")


if __name__ == "__main__":
    main()
