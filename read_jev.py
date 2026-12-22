"""Asks Jev the questions in questions.json about every downloaded release."""
import gzip, json, os, pathlib, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).parent
DATA, MODEL, MAX_CHARS = HERE / "data", "jev-1.16.0", 80_000
QUESTIONS = {k: {"type": "noul", "instructions": v} for k, v in json.loads((HERE / "questions.json").read_text()).items()}


def ask(path):
    out = DATA / "jev" / f"{path.stem}.json"
    if out.exists():
        return json.loads(out.read_text())["tokens"]
    text = gzip.decompress(path.read_bytes()).decode()[:MAX_CHARS]
    if len(text) < 500 or text.startswith("%PDF"):
        return 0  # an empty page, or a PDF whose text cannot be read here
    waits = [2, 8, 30, 60, None]
    while True:
        body = json.dumps({"model": MODEL, "state": {"release": text}, "questions": QUESTIONS}).encode()
        try:
            req = urllib.request.Request("https://api.typesafe.ai/v1/systemone", body, {
                "Authorization": "Bearer " + os.environ["TYPESAFE_API_KEY"], "Content-Type": "application/json", "User-Agent": "market-model/0.1"})
            reply = json.load(urllib.request.urlopen(req, timeout=60))
            break
        except urllib.error.HTTPError as e:
            if e.code == 400 and b"max_tokens_exceeded" in e.read() and len(text) > 5000:
                text = text[: len(text) // 2]  # dense tables use more tokens per character
                continue
            wait = waits.pop(0)
            if wait is None or e.code not in (429, 500, 502, 503, 504):
                print("failed", path.stem, e.code, flush=True)
                return 0
            time.sleep(wait)
        except OSError:
            wait = waits.pop(0)
            if wait is None:
                raise
            time.sleep(wait)
    answers = {k: reply["answers"][k]["noul"] for k in QUESTIONS}
    tokens = reply["usage"]["input_tokens"]
    out.write_text(json.dumps({"model": reply["model"], "tokens": tokens, "chars": len(text), "answers": answers}))
    return tokens


if __name__ == "__main__":
    (DATA / "jev").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as pool:
        tokens = list(pool.map(ask, sorted((DATA / "text").glob("*.gz"))))
    print(f"{sum(t > 0 for t in tokens)} read, {sum(tokens):,} tokens, ${sum(tokens) * 0.042 / 1e6:.2f} at the normal price")
