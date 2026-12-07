"""Local OpenAI-compatible transport for FormaTranslate's segment protocol."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

MODEL = "translategemma:4b"
LANGUAGES = {"en": "English", "pl": "Polish", "de": "German"}
MAX_BODY = 4 * 1024 * 1024
CLIENT = build_opener(ProxyHandler({}))


def model_request(engine, suffix, payload):
    data = json.dumps(payload).encode("utf-8")
    request = Request(engine + suffix, data, {"Content-Type": "application/json"})
    with CLIENT.open(request, timeout=300) as response:
        return json.load(response)


def translate(engine, source, target, text):
    if source not in (*LANGUAGES, "auto") or target not in LANGUAGES:
        raise ValueError("This translation requires an English, Polish or German target.")
    if source == target or not text.strip():
        return text
    source_name = LANGUAGES.get(source, "source language")
    target_name = LANGUAGES[target]
    source_id = source_name if source == "auto" else f"{source_name} ({source})"
    prompt = (
        f"You are a professional {source_id} to {target_name} ({target}) translator. "
        f"Your goal is to accurately convey the meaning and nuances of the original {source_name} "
        f"text while adhering to {target_name} grammar, vocabulary, and cultural sensitivities.\n"
        f"Produce only the {target_name} translation, without any additional explanations or commentary. "
        f"Please translate the following {source_name} text into {target_name}:\n\n\n{text}"
    )
    result = model_request(engine, "/api/chat", {
        "model": MODEL, "messages": [{"role": "user", "content": prompt}],
        "stream": False, "keep_alive": -1, "options": {"temperature": 0},
    })
    content = result["message"]["content"].strip()
    if not content or result.get("done_reason") == "length":
        raise ValueError("TranslateGemma returned an empty or truncated translation.")
    return content


def completion(engine, body):
    messages = body["messages"]
    if body.get("stream") or body.get("model") != MODEL:
        raise ValueError("Only non-streaming requests for the bundled model are available.")
    last = messages[-1]
    if last.get("role") != "user" or not isinstance(last.get("content"), str):
        raise ValueError("A plain-text request is required for this translation.")
    try:
        job = json.loads(last["content"])
    except ValueError:
        job = None
    if isinstance(job, dict) and isinstance(job.get("segments"), list) and "drafts" not in job:
        result = {"segments": [
            {"id": item["id"], "text": translate(
                engine, job["source_language"], job["target_language"], item["text"]
            )} for item in job["segments"]
        ]}
        return {
            "id": "forma-local", "object": "chat.completion", "model": MODEL,
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": json.dumps(result, ensure_ascii=False)}}],
        }
    # Keep upstream compatibility requests available on the local endpoint.
    return model_request(engine, "/v1/chat/completions", body)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.reply(200, {"ok": True})
        elif self.path == "/v1/models":
            self.reply(200, {"object": "list", "data": [{"id": MODEL, "object": "model"}]})
        else:
            self.reply(404, {"error": {"message": "Unknown local endpoint"}})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.reply(404, {"error": {"message": "Unknown local endpoint"}})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise ValueError("Invalid request size.")
            body = json.loads(self.rfile.read(length))
            self.reply(200, completion(self.server.engine, body))
        except HTTPError as error:
            self.reply(error.code, {"error": {"message": "Local model rejected the request."}})
        except (KeyError, TypeError, IndexError, ValueError) as error:
            self.reply(400, {"error": {"message": str(error)}})
        except OSError:
            self.reply(502, {"error": {"message": "Local model is unavailable."}})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine-port", type=int, required=True)
    parser.add_argument("--port-file", type=Path, required=True)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.engine = f"http://127.0.0.1:{args.engine_port}"
        temporary = args.port_file.with_suffix(".tmp")
        temporary.write_text(str(server.server_port), encoding="ascii")
        temporary.replace(args.port_file)
        server.serve_forever()


if __name__ == "__main__":
    main()
