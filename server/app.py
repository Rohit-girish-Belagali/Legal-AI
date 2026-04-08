import json
import os
from io import StringIO

from flask import Flask, jsonify, request
from flask_cors import CORS
from textblob import TextBlob

try:
    import PyPDF4 as PyPDF2
except ImportError:
    try:
        import PyPDF2
    except ImportError:
        PyPDF2 = None

import google.generativeai as genai

# --------------- Config ---------------
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "AIzaSyBEe2pRlEw5TFEgxmjMjCpFQBzV1VezOso")
genai.configure(api_key=GEMINI_API_KEY)

# Fallback chain: try models in order if one is rate-limited
GEMINI_MODELS = ["gemini-2.5-flash-lite", "gemini-2.0-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"]


def call_gemini(prompt):
    """Try multiple Gemini models, falling back on rate-limit errors."""
    last_error = None
    for model_name in GEMINI_MODELS:
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(prompt)
            return response
        except Exception as e:
            last_error = e
            err_str = str(e)
            if "429" in err_str or "quota" in err_str.lower():
                print(f"Rate limited on {model_name}, trying next...")
                continue
            raise  # non-rate-limit error, raise immediately
    raise last_error  # all models failed

app = Flask(__name__)
CORS(app)


# --------------- Helpers ---------------
def load_questions_short():
    questions_short = []
    with open('data/questions_short.txt', encoding="utf8") as f:
        questions_short = f.readlines()
    return questions_short


def getContractAnalysis(selected_response):
    if selected_response == "":
        return "No answer found in document"
    blob = TextBlob(selected_response)
    polarity = blob.sentiment.polarity
    if polarity > 0:
        return "Positive"
    elif polarity < 0:
        return "Negative"
    else:
        return "Neutral"


def extract_text_from_file(file_storage):
    """Extract text from uploaded PDF or TXT file."""
    filename = (file_storage.filename or '').lower()

    if filename.endswith('.pdf'):
        if PyPDF2 is None:
            raise ValueError("PDF support not installed")
        reader = PyPDF2.PdfFileReader(file_storage)
        pages = []
        for i in range(reader.getNumPages()):
            text = reader.getPage(i).extractText()
            if text:
                pages.append(text)
        return '\n'.join(pages)
    else:
        raw = file_storage.read()
        try:
            return raw.decode('utf-8')
        except UnicodeDecodeError:
            return raw.decode('latin-1')


questions_short = load_questions_short()


# --------------- Routes ---------------
@app.route('/health')
def health():
    return jsonify({"status": "ok"})


@app.route('/v2/contracts/answer', methods=['POST'])
def v2_contracts_answer():
    """Gemini-powered contract Q&A endpoint with native PDF support."""
    file = request.files.get('file')
    question = request.form.get('question', '')

    if not file:
        return jsonify({"error": "No file uploaded"}), 400
    if not question.strip():
        return jsonify({"error": "No question provided"}), 400

    filename = (file.filename or '').lower()
    file_bytes = file.read()

    if not file_bytes:
        return jsonify({"error": "Empty file"}), 400

    prompt_text = f"""You are a legal contract analyst. Answer the following question based ONLY on the uploaded contract document.

QUESTION: {question}

Respond in this exact JSON format (no markdown, no code fences):
{{
  "answer": "Your detailed answer based on the contract",
  "relevant_sections": [
    {{"rank": 1, "score": 0.95, "chunk": "exact quote from the contract that supports your answer"}},
    {{"rank": 2, "score": 0.80, "chunk": "another supporting quote if available"}}
  ]
}}

If the answer cannot be found in the contract, set answer to "No answer found in the provided contract document." and leave relevant_sections empty.
"""

    try:
        # Build content parts for Gemini
        if filename.endswith('.pdf'):
            # Send PDF directly to Gemini — native multimodal support
            content_parts = [
                prompt_text,
                {"mime_type": "application/pdf", "data": file_bytes}
            ]
        else:
            # TXT: decode and include as text
            try:
                text = file_bytes.decode('utf-8')
            except UnicodeDecodeError:
                text = file_bytes.decode('latin-1')
            content_parts = [
                f"{prompt_text}\n\nCONTRACT TEXT:\n\"\"\"\n{text[:30000]}\n\"\"\""
            ]

        response = call_gemini(content_parts)
        raw = response.text.strip()

        # Strip markdown code fences if present
        if raw.startswith('```'):
            raw = raw.split('\n', 1)[1] if '\n' in raw else raw[3:]
        if raw.endswith('```'):
            raw = raw[:-3].strip()
        if raw.startswith('json'):
            raw = raw[4:].strip()

        data = json.loads(raw)
        answer_text = data.get('answer', 'No answer found')
        sections = data.get('relevant_sections', [])

        top_k = []
        for s in sections[:5]:
            top_k.append({
                "rank": s.get("rank", 0),
                "score": s.get("score", 0),
                "chunk": s.get("chunk", "")
            })

        return jsonify({
            "answer": answer_text,
            "top_k": top_k,
            "analyse": getContractAnalysis(answer_text)
        })

    except json.JSONDecodeError:
        # Gemini returned text but not valid JSON — return as plain answer
        return jsonify({
            "answer": response.text.strip() if response else "Failed to parse response",
            "top_k": [],
            "analyse": "Neutral"
        })
    except Exception as e:
        print(f"Gemini error: {e}")
        return jsonify({"error": str(e)}), 500



@app.route('/questionsshort')
def getQuestionsShort():
    return jsonify(questions_short)


@app.route('/contracts/', methods=["POST"])
def getContractResponse():
    """Legacy endpoint (kept for compatibility)."""
    file = request.files.get("file")
    question = request.form.get('question', '')

    if not file or not question:
        return "Unable to call model, please select question and contract"

    try:
        paragraph = extract_text_from_file(file)
    except Exception:
        return "Failed to read file"

    if not paragraph.strip():
        return "Unable to extract text from file"

    context = paragraph[:30000]
    prompt = f"""Answer this question about the legal contract. Be concise.

Contract: {context}

Question: {question}

Answer:"""

    try:
        response = call_gemini(prompt)
        answer_text = response.text.strip()
        return jsonify([{
            "answer": answer_text,
            "probability": "95%",
            "analyse": getContractAnalysis(answer_text)
        }])
    except Exception as e:
        return jsonify([{"answer": f"Error: {e}", "probability": "", "analyse": "Neutral"}])


@app.route('/contracts/paraphrase/<path:selected_response>', methods=['GET'])
def getContractParaphrase(selected_response):
    if selected_response == "":
        return "No answer found in document"

    prompt = f"Paraphrase the following legal text in 3 different ways, keeping the legal meaning intact. Return as a JSON array of strings.\n\nText: {selected_response}"
    try:
        response = call_gemini(prompt)
        raw = response.text.strip()
        if raw.startswith('```'):
            raw = raw.split('\n', 1)[1] if '\n' in raw else raw[3:]
        if raw.endswith('```'):
            raw = raw[:-3].strip()
        if raw.startswith('json'):
            raw = raw[4:].strip()
        paraphrases = json.loads(raw)
        return jsonify(paraphrases)
    except Exception:
        return jsonify([selected_response])


@app.route('/get_response', methods=['POST'])
def get_response():
    question = request.form['selected_response']
    with open('responses.json', 'r') as file:
        responses = json.load(file)
        for response in responses:
            if response['question'] == question:
                return response['answer']
    return "Response not found"


if __name__ == '__main__':
    app.run()