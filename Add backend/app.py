import os
import json
import time
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from openai import OpenAI

# إعداد Flask
app = Flask(__name__, static_folder="frontend", static_url_path="")
CORS(app)

# قراءة المتغيرات البيئية
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY not set")

client = OpenAI(api_key=OPENAI_API_KEY)

# حماية بسيطة من الطلبات المتكررة
last_request_time = {}

RATE_LIMIT_SECONDS = 3

SYSTEM_PROMPT = """
You are a privacy policy analyzer.
RETURN ONLY VALID JSON following this schema:

{
  "riskLevel": "safe|medium|danger",
  "confidenceScore": 0-100,
  "dataCollected": [],
  "purpose": "",
  "thirdPartySharing": "",
  "dataRetention": "",
  "userRights": [],
  "warnings": [],
  "recommendation": ""
}
"""

@app.route("/")
def serve_index():
    return send_from_directory("frontend", "index.html")

@app.route("/health", methods=["POST"])
def health():
    return jsonify({"ok": True})

@app.route("/analyze", methods=["POST"])
def analyze():
    ip = request.remote_addr
    now = time.time()

    if ip in last_request_time and now - last_request_time[ip] < RATE_LIMIT_SECONDS:
        return jsonify({"error": "rate_limited"}), 429

    last_request_time[ip] = now

    data = request.get_json()
    text = data.get("text", "").strip()

    if not text:
        return jsonify({"error": "empty_text"}), 400

    # تقطيع النص الطويل
    MAX_CHARS = 30000
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS]

    try:
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text}
            ],
            temperature=0.0,
            max_tokens=800
        )

        content = response.choices[0].message.content.strip()

        try:
            parsed = json.loads(content)
            return jsonify(parsed)
        except:
            return jsonify({
                "riskLevel": "medium",
                "confidenceScore": 50,
                "dataCollected": [],
                "purpose": "Parsing failed",
                "thirdPartySharing": "unknown",
                "dataRetention": "unclear",
                "userRights": [],
                "warnings": ["AI parse error"],
                "recommendation": "Review manually"
            })

    except Exception as e:
        return jsonify({"error": "ai_error", "detail": str(e)[:120]}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", 3000))
    app.run(host="0.0.0.0", port=port)
