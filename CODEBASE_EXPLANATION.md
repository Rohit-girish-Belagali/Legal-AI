# Legal AI — Codebase Explanation (In-Depth)

This document explains every file in the project, how the pieces connect, and the full request lifecycle from user click to AI answer.

---

## Table of Contents

1. [High-Level Architecture](#1-high-level-architecture)
2. [Project Structure](#2-project-structure)
3. [Frontend (client/)](#3-frontend-client)
4. [Backend (server/)](#4-backend-server)
5. [Authentication Flow](#5-authentication-flow)
6. [Contract Q&A Flow](#6-contract-qa-flow-end-to-end)
7. [Data Files](#7-data-files)
8. [Configuration & Environment](#8-configuration--environment)
9. [Docker Setup](#9-docker-setup)

---

## 1. High-Level Architecture

```
┌──────────────────────────────────┐
│         User's Browser           │
│   http://localhost:3000          │
└────────────┬─────────────────────┘
             │  HTTP requests
             ▼
┌──────────────────────────────────┐
│    Frontend (Next.js + React)    │
│    Port 3000                     │
│                                  │
│  • Landing page (index.tsx)      │
│  • Auth (NextAuth.js + Google)   │
│  • Dashboard (dashboard.tsx)     │
│    - File upload                 │
│    - Q&A chat interface          │
│    - Contract intelligence panel │
└────────────┬─────────────────────┘
             │  API calls (fetch)
             ▼
┌──────────────────────────────────┐
│    Backend (Flask + Python)      │
│    Port 5000                     │
│                                  │
│  • /health → status check        │
│  • /v2/contracts/answer → Q&A    │
│  • /contracts/paraphrase/:text   │
│  • /questionsshort               │
└────────────┬─────────────────────┘
             │  API call
             ▼
┌──────────────────────────────────┐
│    Google Gemini API             │
│    (gemini-2.5-flash-lite)       │
│                                  │
│  Receives raw PDF + question     │
│  Returns structured JSON answer  │
└──────────────────────────────────┘
```

---

## 2. Project Structure

```
Legal-AI/
├── client/                          # Next.js frontend
│   ├── pages/
│   │   ├── _app.tsx                 # App wrapper (auth provider, global CSS)
│   │   ├── index.tsx                # Landing/home page
│   │   ├── dashboard.tsx            # Main contract Q&A interface
│   │   ├── dashboard.module.css     # Dashboard styles (CSS module)
│   │   ├── styles.css               # Global page styles
│   │   ├── api/
│   │   │   └── auth/
│   │   │       └── [...nextauth].ts # NextAuth configuration (Google OAuth)
│   │   ├── protected.tsx            # Example protected page
│   │   ├── admin.tsx                # Example admin page
│   │   ├── client.tsx               # Client-side session example
│   │   ├── server.tsx               # Server-side session example
│   │   ├── me.tsx                   # User profile page
│   │   └── api-example.tsx          # API usage example
│   ├── components/
│   │   ├── navbar.tsx               # Top navigation bar with auth state
│   │   ├── banner.tsx               # Hero banner on landing page
│   │   ├── skills.tsx               # Features/skills section
│   │   ├── projects.tsx             # Developers/projects section
│   │   ├── projectCard.tsx          # Individual project card
│   │   ├── contact.tsx              # Contact form section
│   │   ├── newsletter.tsx           # Newsletter signup
│   │   ├── mailchimpform.tsx        # Mailchimp integration
│   │   ├── header.tsx               # Auth-aware header (sign in/out)
│   │   ├── footer.tsx               # Footer component
│   │   ├── foooter.tsx              # Landing page footer
│   │   ├── layout.tsx               # Page layout wrapper
│   │   └── access-denied.tsx        # Shown when not authenticated
│   ├── styles/
│   │   └── demo.css                 # Landing page animations & styles
│   ├── .env                         # Environment variables (NOT committed)
│   ├── package.json                 # Node dependencies
│   └── tsconfig.json                # TypeScript config
│
├── server/                          # Flask backend
│   ├── app.py                       # Main Flask app (all API routes)
│   ├── predict.py                   # RoBERTa model inference (legacy)
│   ├── paraphrase.py                # T5 paraphrasing model (legacy)
│   ├── requirements.txt             # Python dependencies
│   ├── data/
│   │   ├── questions_short.txt      # 41 pre-defined legal questions
│   │   ├── questions.txt            # Full question bank
│   │   ├── contract-1.txt           # Sample contract 1
│   │   ├── contract-2.txt           # Sample contract 2
│   │   └── contract-3.txt           # Sample contract 3
│   ├── responses.json               # Pre-defined Q&A responses
│   ├── nbest.json                   # Cached model predictions
│   └── Dockerfile                   # Docker config for backend
│
├── docker-compose.yml               # Multi-container Docker setup
├── README.md                        # Setup guide
└── .gitignore                       # Files excluded from git
```

---

## 3. Frontend (client/)

### 3.1 `_app.tsx` — Application Root

This is the **entry point** for every page. It wraps the entire app with:

- **`SessionProvider`** (from `next-auth/react`): Provides authentication session data to all pages and components. Any component can call `useSession()` to check if the user is logged in.
- **`SSRProvider`** (from `react-bootstrap`): Ensures server-side rendering works correctly with Bootstrap components.
- **Global CSS imports**: Loads `styles.css` (page-level styles) and `demo.css` (landing page animations).
- **`<Head>`**: Sets the page title to "Legal Ai" and the favicon.

**How it works**: Every page component is rendered inside `<Component {...pageProps} />`. The `session` is extracted from page props and passed to `SessionProvider`, so authentication state is available everywhere without re-fetching.

---

### 3.2 `index.tsx` — Landing Page

The homepage that users see first at `http://localhost:3000/`. It is a **marketing/portfolio-style page** composed of 6 sections:

| Component | Purpose |
|-----------|---------|
| `<NavBar />` | Top navigation with Home, Features, Developers links + sign in/out |
| `<Banner />` | Hero section with tagline, description, and "Get Started" button |
| `<Skills />` | Feature highlights (legal analysis capabilities) |
| `<Projects />` | Developer profiles/team section |
| `<Contact />` | Contact form for inquiries |
| `<Foooter />` | Footer with links and credits |

The **"Get Started"** button in the Banner links to `/dashboard`, which is the main app.

---

### 3.3 `dashboard.tsx` — Main Contract Q&A Interface (The Core Feature)

This is the **most important frontend file** — the actual AI-powered contract analysis dashboard. It has 422 lines and contains two React components:

#### Component 1: `FileUpload` (Main Dashboard)

**State variables:**
| Variable | Type | Purpose |
|----------|------|---------|
| `messages` | `ChatMessage[]` | Stores the conversation history (user questions + AI answers) |
| `activeSourceRank` | `number | null` | Tracks which cited source is currently selected |
| `isLoading` | `boolean` | Shows loading state during API calls |
| `error` | `string | null` | Displays error messages |
| `suggestedQuestions` | `string[]` | 5 pre-built questions users can click |
| `questionDraft` | `string` | Current text in the question input box |
| `file` | `File | null` | The uploaded contract file (PDF or TXT) |
| `backendOk` | `boolean | null` | Whether the backend server is reachable |
| `processingStep` | `string` | Current step in the processing animation |

**Key behaviors:**

1. **Backend health check** (line 42-47): On mount, fetches `{BACKEND_URL}/health`. If it responds with HTTP 200, shows "Backend online" badge. Otherwise shows "Backend offline".

2. **`runAsk(question)` function** (line 64-124): The core function that:
   - Validates a file is uploaded and question is not empty
   - Adds the user's question to the chat messages
   - Starts a fake progress animation (parsing → extracting → indexing → answering) using `setTimeout`
   - Sends a `POST` request to `{BACKEND_URL}/v2/contracts/answer` with:
     - `file`: The uploaded contract file
     - `question`: The user's question
   - Expects back JSON: `{ answer: string, top_k: Array<{rank, score, chunk}> }`
   - Adds the AI's answer to the chat messages with source citations
   - If the answer contains "no answer found", shows a friendly fallback message

3. **Auth guard** (line 129-134): If the user is not logged in (`status === "unauthenticated"`), renders the `<AccessDenied />` component instead of the dashboard.

4. **Three-column layout:**
   - **Left column**: Document upload zone, processing steps indicator, and 5 suggested questions
   - **Center column**: Chat interface showing conversation history with cited answers
   - **Right column**: `<InsightsPanel />` with contract intelligence

#### Component 2: `InsightsPanel`

Shows contract metadata with two tabs:
- **Insights tab**: Displays summary, key parties, important dates, risk warnings (placeholder text — "coming next")
- **Clauses tab**: Shows cited source chunks from the AI's answers. Each source has a rank, match percentage, and the actual text excerpt from the contract

---

### 3.4 `navbar.tsx` — Navigation Bar

A responsive Bootstrap navbar that:
- Shows the **Legal AI logo** on the left
- Has navigation links: **Home**, **Features**, **Developers**
- Tracks scroll position — adds `scrolled` CSS class when user scrolls past 50px
- Shows **"Get Started"** button when user is NOT logged in (triggers Google sign-in)
- Shows **user avatar** and **"Sign Out"** link when user IS logged in
- Highlights the active navigation link

---

### 3.5 `banner.tsx` — Hero Banner

The landing page hero section with:
- **Animated text rotation**: Cycles through "Web Developer", "Web Designer", "UI/UX Designer" with a typewriter effect (currently commented out in the rendered JSX)
- **Tagline**: "Welcome to Legal AI"
- **Main heading**: "Discover the power of innovation with AI."
- **Description paragraph**: Explains the value proposition of automated legal analysis
- **CTA button**: "Get Started for free" → links to `/dashboard`
- **Hero image**: Loaded from an external URL (postimg.cc)
- Uses `react-on-screen` (`TrackVisibility`) for scroll-triggered animations

---

### 3.6 `header.tsx` — Auth Header

A reusable authentication header component that:
- Shows "You are not signed in" + "Sign in" button when logged out
- Shows user avatar, email/name, and "Sign out" button when logged in
- Includes navigation links to all pages (Home, Client, Server, Protected, API, Admin, Me)
- Used on non-landing pages

---

### 3.7 `access-denied.tsx` — Access Guard

A simple component shown when unauthenticated users try to access protected pages (like `/dashboard`). Displays:
- **"Access Denied"** heading
- **"You must be signed in"** link that triggers the sign-in flow via `signIn()` from next-auth

---

### 3.8 `[...nextauth].ts` — Authentication Configuration

The **NextAuth.js catch-all API route** that handles all auth endpoints (`/api/auth/*`):

**Providers configured:**
- **Google OAuth** — enabled when `GOOGLE_ID` and `GOOGLE_SECRET` environment variables are set
- **GitHub OAuth** — enabled when `GITHUB_ID` and `GITHUB_SECRET` are set
- **Facebook OAuth** — enabled when `FACEBOOK_ID` and `FACEBOOK_SECRET` are set
- Twitter, Auth0, Apple, Email — commented out but ready to enable

**Key settings:**
- `secret`: Uses `NEXTAUTH_SECRET` from environment for JWT encryption
- `theme.colorScheme`: Set to `"dark"` for the sign-in page
- **JWT callback**: Automatically assigns `userRole = "admin"` to every authenticated user's token

**How it works**: When a user clicks "Sign in", NextAuth redirects them to Google's OAuth consent screen. After granting permission, Google redirects back to `/api/auth/callback/google` with an authorization code. NextAuth exchanges this code for user info (name, email, image) and creates a session.

---

### 3.9 `dashboard.module.css` — Dashboard Styles

CSS Module scoped styles for the dashboard with:
- Dark theme color scheme (backgrounds: `#0b0f19`, `#131825`)
- Card-based layout with semi-transparent backgrounds
- Chat message styling (user messages vs AI responses)
- Processing step indicators with animated dots
- Source citation chips with hover/active states
- Responsive grid layout (3 columns → single column on mobile)
- Pill badges for backend status (green = online, yellow = offline)

---

## 4. Backend (server/)

### 4.1 `app.py` — Main API Server

The Flask application with 269 lines. Here is every section explained:

#### Imports & Configuration (Lines 1-24)
```python
import google.generativeai as genai

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "AIzaSyBE...")
genai.configure(api_key=GEMINI_API_KEY)
GEMINI_MODELS = ["gemini-2.5-flash-lite", "gemini-2.0-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"]
```
- Initializes the Google Gemini API with the API key
- Defines a **fallback chain** of 4 Gemini models to handle rate limiting

#### `call_gemini(prompt)` — Model Fallback Function (Lines 27-42)
```
For each model in GEMINI_MODELS:
   Try generating content → return response
   If 429 error (rate limit) → try next model
   If other error → raise immediately
If all models fail → raise last error
```
This is the **resilience layer** — if one model's quota is exhausted, it automatically tries the next one. This prevents the app from failing due to rate limits.

#### `load_questions_short()` (Lines 49-53)
Reads `data/questions_short.txt` line by line. These are 41 pre-defined legal questions like "What is the Termination clause?" used for the suggested questions feature.

#### `getContractAnalysis(text)` — Sentiment Analysis (Lines 56-66)
Uses **TextBlob** (NLP library) to analyze the sentiment polarity of an answer:
- Polarity > 0 → "Positive" (favorable clause)
- Polarity < 0 → "Negative" (risky clause)
- Polarity = 0 → "Neutral"

This gives users a quick risk assessment of each extracted clause.

#### `extract_text_from_file(file)` — File Reader (Lines 69-88)
Legacy text extraction function (kept for the old `/contracts/` endpoint):
- **PDFs**: Uses PyPDF4 to read each page and join the text
- **TXT files**: Reads raw bytes, tries UTF-8 then falls back to Latin-1 encoding

#### ROUTE: `GET /health` (Lines 95-97)
Returns `{"status": "ok"}`. The frontend hits this on page load to show the "Backend online/offline" badge.

#### ROUTE: `POST /v2/contracts/answer` — Main Q&A Endpoint (Lines 100-189)

This is the **primary endpoint** the dashboard uses. Full flow:

1. **Receive request**: Gets the uploaded file and question from `FormData`
2. **Validate**: Checks that both file and question exist
3. **Read raw file bytes**: `file_bytes = file.read()`
4. **Build prompt**: Creates a detailed prompt instructing Gemini to:
   - Act as a legal contract analyst
   - Answer ONLY based on the uploaded document
   - Return structured JSON with `answer` + `relevant_sections`
5. **Send to Gemini**:
   - **For PDFs**: Sends the raw PDF bytes directly as multimodal input (`mime_type: "application/pdf"`). This is crucial — Gemini reads the PDF natively, avoiding corrupted text extraction.
   - **For TXT**: Decodes the text and includes it inline in the prompt.
6. **Parse response**: Strips markdown code fences, parses JSON
7. **Build `top_k` array**: Extracts cited source sections with rank, score, and chunk text
8. **Return JSON**: `{ answer, top_k, analyse }`

**Error handling:**
- If Gemini returns text that isn't valid JSON → returns the raw text as the answer
- If any other error → returns HTTP 500 with error message

#### ROUTE: `POST /contracts/` — Legacy Q&A (Lines 198-233)
The original endpoint kept for backward compatibility. Uses text extraction instead of native PDF sending. Simpler prompt, simpler response format.

#### ROUTE: `GET /contracts/paraphrase/<text>` — Paraphrase (Lines 236-254)
Takes a legal text and asks Gemini to paraphrase it 3 different ways while preserving legal meaning. Returns a JSON array of paraphrased strings.

#### ROUTE: `POST /get_response` — Static Responses (Lines 257-265)
Looks up pre-defined answers from `responses.json`. Used for frequently asked standard questions.

#### ROUTE: `GET /questionsshort` (Lines 193-195)
Returns the list of 41 pre-defined legal questions as JSON.

---

### 4.2 `predict.py` — RoBERTa Model (Legacy)

**Status**: Legacy code — no longer used in the active endpoints but kept for reference.

This file implements **extractive question answering** using the `marshmellow77/roberta-base-cuad` model (a RoBERTa model fine-tuned on the CUAD legal dataset).

**How it worked:**
1. Load the pre-trained model and tokenizer from HuggingFace
2. Convert the question + contract text into `SquadExample` format
3. Tokenize into features with sliding window (`doc_stride=256`) for long documents
4. Run inference through the model to get start/end logit predictions
5. Use `compute_predictions_logits` to convert logits into actual text spans
6. Return the top-5 candidate answers with confidence scores

**Why it was replaced**: The model needed to be downloaded (~500MB), took 20+ seconds for inference on CPU, and had limited understanding compared to Gemini.

---

### 4.3 `paraphrase.py` — T5 Paraphraser (Legacy)

**Status**: Legacy code — replaced by Gemini-based paraphrasing in `app.py`.

Uses the `humarin/chatgpt_paraphraser_on_T5_base` model to generate paraphrases:
- Lazy-loads the model on first use (decorated with `@lru_cache`)
- Uses beam search with 5 beams and diversity penalty for varied outputs
- Returns 5 different paraphrases of the input text

---

## 5. Authentication Flow

```
User clicks "Get Started" or "Sign in"
          │
          ▼
NextAuth redirects to Google OAuth
(https://accounts.google.com/...)
          │
          ▼
User grants permission on Google's page
          │
          ▼
Google redirects back to:
/api/auth/callback/google?code=xxx
          │
          ▼
[...nextauth].ts exchanges code for user info
          │
          ▼
NextAuth creates encrypted JWT session cookie
          │
          ▼
User is now logged in → redirected to /dashboard
          │
          ▼
Every page calls useSession() to check auth state
```

**Session data available everywhere:**
- `session.user.name` — User's display name
- `session.user.email` — User's email
- `session.user.image` — User's Google profile picture URL

---

## 6. Contract Q&A Flow (End-to-End)

Here is exactly what happens when a user uploads a PDF and clicks "What is the termination clause?":

```
1. User uploads "Rent_Agreement.pdf" via <input type="file">
   → Stored in React state: setFile(file)

2. User clicks "What is the termination clause?"
   → runAsk("What is the termination clause?") is called

3. Frontend creates FormData:
   FormData { file: Rent_Agreement.pdf, question: "What is the termination clause?" }

4. Frontend sends POST to http://127.0.0.1:5000/v2/contracts/answer
   with the FormData in the request body

5. Flask backend receives the request in v2_contracts_answer()
   → Reads file bytes: file_bytes = file.read()
   → Detects .pdf extension

6. Backend builds content_parts for Gemini:
   [
     "You are a legal contract analyst...\nQUESTION: What is the termination clause?\n...",
     { mime_type: "application/pdf", data: <raw PDF bytes> }
   ]

7. call_gemini(content_parts) is called
   → Tries gemini-2.5-flash-lite first
   → Creates GenerativeModel, calls generate_content()
   → Sends prompt + PDF to Google's API

8. Gemini API reads the PDF natively and returns:
   {
     "answer": "The termination clause states that either party may terminate
                this agreement with 30 days written notice...",
     "relevant_sections": [
       { "rank": 1, "score": 0.95, "chunk": "Either party may terminate..." },
       { "rank": 2, "score": 0.82, "chunk": "Upon termination, the tenant..." }
     ]
   }

9. Backend parses JSON, runs sentiment analysis on the answer
   → getContractAnalysis("The termination clause...") → "Neutral"

10. Backend returns to frontend:
    { answer: "...", top_k: [{rank, score, chunk}...], analyse: "Neutral" }

11. Frontend receives response, updates chat messages:
    → Adds { role: "assistant", content: answer, sources: top_k }
    → processingStep changes to "ready"

12. User sees the answer in the chat + source citations
    → Can click "Source 1 • 95%" to highlight the relevant clause
    → Can switch to "Clauses" tab to see all cited sections
```

---

## 7. Data Files

### `data/questions_short.txt`
Contains 41 pre-defined legal questions covering common contract analysis needs:
- Termination clauses, expiration dates, renewal terms
- Payment obligations, penalties, liability limits
- Confidentiality, non-compete, IP ownership
- Dispute resolution, governing law, arbitration

### `data/questions.txt`
Expanded question bank with more detailed variations.

### `data/contract-1.txt`, `contract-2.txt`, `contract-3.txt`
Sample contract texts for testing. Used during development to test the model predictions.

### `responses.json`
Pre-defined JSON mapping of question → answer pairs for the `/get_response` endpoint.

### `nbest.json`
Cached output from the RoBERTa model (legacy). Contains the top-5 predictions with probabilities for the last model run.

---

## 8. Configuration & Environment

### `client/.env`
```env
NEXTAUTH_URL=http://localhost:3000        # Base URL for NextAuth
NEXTAUTH_SECRET=<base64-string>           # JWT encryption key
GOOGLE_ID=<google-client-id>              # Google OAuth Client ID
GOOGLE_SECRET=<google-client-secret>      # Google OAuth Client Secret
NEXT_PUBLIC_BACKEND_URL=http://127.0.0.1:5000  # Flask backend URL
```

### `server/app.py` (hardcoded / env var)
```python
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "<default-key>")
```

### `client/package.json` — Key Dependencies
| Package | Purpose |
|---------|---------|
| `next` | React framework with SSR |
| `next-auth` | Authentication (Google, GitHub, Facebook) |
| `react-bootstrap` | UI components (Navbar, Grid, Cards) |
| `axios` | HTTP client (available but dashboard uses fetch) |
| `animate.css` | CSS animations for landing page |
| `react-on-screen` | Scroll-triggered visibility animations |
| `react-multi-carousel` | Carousel component |

### `server/requirements.txt` — Key Dependencies
| Package | Purpose |
|---------|---------|
| `flask` | Web framework for API server |
| `flask-cors` | Cross-Origin Resource Sharing (allows frontend to call backend) |
| `google-generativeai` | Google Gemini API SDK |
| `textblob` | NLP sentiment analysis |
| `PyPDF4` | PDF text extraction (legacy) |
| `torch` + `transformers` | RoBERTa model (legacy) |

---

## 9. Docker Setup

### `docker-compose.yml`
Defines two services:
- **frontend**: Builds from `client/Dockerfile`, exposes port 3000
- **backend**: Builds from `server/Dockerfile`, exposes port 5001 → 8000

> **Note**: The docker-compose references `./server_v2` as the backend context, but the actual folder is `./server`. This needs fixing if using Docker.

### `client/Dockerfile`
Standard Next.js Docker setup — installs dependencies, builds, and starts the production server.

### `server/Dockerfile`
Python Flask Docker setup — installs requirements and runs with gunicorn.
