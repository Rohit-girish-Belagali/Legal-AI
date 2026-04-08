# Legal AI Assistant

Upload a legal contract (PDF or TXT) and ask questions about it. Powered by Google Gemini API with native PDF understanding.

## Prerequisites

- **Node.js** (v18+) — [Download](https://nodejs.org/)
- **Python** (v3.9+) — [Download](https://www.python.org/downloads/)
- **Git** — [Download](https://git-scm.com/)
- **Google Gemini API Key** — [Get one free](https://aistudio.google.com/apikey)
- **Google OAuth Credentials** (for login) — [Google Cloud Console](https://console.cloud.google.com/apis/credentials)

---

## Step-by-Step Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Rohit-girish-Belagali/Legal-AI.git
cd Legal-AI
```

### 2. Setup the Backend (Flask + Gemini API)

```bash
cd server

# Create a Python virtual environment
python3 -m venv .venv

# Activate it
# macOS/Linux:
source .venv/bin/activate
# Windows:
# .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
pip install google-generativeai

# Go back to project root
cd ..
```

### 3. Setup the Frontend (Next.js)

```bash
cd client

# Install Node.js dependencies
npm install

# Go back to project root
cd ..
```

### 4. Create Environment Files

#### Backend: No env file needed (API key is set in `server/app.py` or via environment variable)

Optionally set via environment variable:
```bash
export GEMINI_API_KEY=your_gemini_api_key_here
```

#### Frontend: Create `client/.env`

```bash
# Create the file
cat > client/.env << 'EOF'
# NextAuth
NEXTAUTH_URL=http://localhost:3000

# Generate your own with: openssl rand -base64 32
NEXTAUTH_SECRET=your_secret_here

# Google OAuth (get from Google Cloud Console)
GOOGLE_ID=your_google_client_id_here
GOOGLE_SECRET=your_google_client_secret_here

# Backend URL
NEXT_PUBLIC_BACKEND_URL=http://127.0.0.1:5000
EOF
```

> **To generate NEXTAUTH_SECRET**, run: `openssl rand -base64 32`

### 5. Setup Google OAuth (for login)

1. Go to [Google Cloud Console](https://console.cloud.google.com/apis/credentials)
2. Create a new project (or select existing)
3. Go to **APIs & Services → Credentials**
4. Click **Create Credentials → OAuth 2.0 Client ID**
5. Set Application Type to **Web application**
6. Add Authorized redirect URI: `http://localhost:3000/api/auth/callback/google`
7. Copy the **Client ID** and **Client Secret** into `client/.env`

### 6. Run the Application

Open **two terminal windows**:

**Terminal 1 — Start the Backend:**
```bash
cd server
source .venv/bin/activate    # macOS/Linux
# .venv\Scripts\activate     # Windows
python app.py
```
> Backend runs at: http://127.0.0.1:5000

**Terminal 2 — Start the Frontend:**
```bash
cd client
npm run dev
```
> Frontend runs at: http://localhost:3000

### 7. Use the App

1. Open http://localhost:3000 in your browser
2. Sign in with Google
3. Upload a contract (PDF or TXT)
4. Ask questions like:
   - "What is the termination clause?"
   - "Summarize this contract"
   - "When does the contract expire?"
   - "Who is responsible for payment?"

---

## Project Structure

```
Legal-AI/
├── client/                 # Next.js frontend
│   ├── pages/              # App pages (dashboard, login)
│   ├── components/         # React components
│   ├── styles/             # CSS modules
│   ├── .env                # Frontend env config (create this)
│   └── package.json
├── server/                 # Flask backend
│   ├── app.py              # Main API server (Gemini-powered)
│   ├── requirements.txt    # Python dependencies
│   └── data/               # Question templates
├── docker-compose.yml      # Docker config (optional)
└── README.md
```

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Frontend | Next.js, React, TypeScript |
| Backend | Flask, Python |
| AI Model | Google Gemini API (2.5-flash-lite) |
| Auth | NextAuth.js + Google OAuth |
| PDF Processing | Gemini native PDF support |

## Troubleshooting

| Issue | Fix |
|-------|-----|
| "Backend offline" badge | Make sure Flask server is running on port 5000 |
| Google login fails | Check OAuth redirect URI includes `/api/auth/callback/google` |
| 429 rate limit error | Wait 60s or get a new API key from [AI Studio](https://aistudio.google.com/apikey) |
| Answers not referencing document | Make sure you're uploading PDF (not image scans) |
