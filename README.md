# DocuMind

DocuMind is an intelligent AI-powered platform that unifies **unstructured document intelligence (Hybrid RAG)** and **structured database analytics (Natural Language to SQL)** into a single conversational interface. Built specifically for academic examination preparation, technical document querying, and relational database analytics, DocuMind allows users to ingest complex PDF documents, ask questions with marks-scaled answer depths, and execute natural language queries against enterprise SQL databases.

---

## 1. Project Overview

### Core Capabilities
- **Hybrid Retrieval-Augmented Generation (RAG):** Combines dense vector similarity search via Qdrant (`bge-m3`) with sparse lexical keyword matching via PostgreSQL (`BM25Okapi`), fused using Reciprocal Rank Fusion (RRF with constant $k=60$).
- **Natural Language to SQL (Text-to-SQL):** Translates plain English questions into verified PostgreSQL queries against connected relational databases (e.g., Netflix database), validated via Abstract Syntax Tree (AST) analysis with read-only safety guardrails.
- **Two-Factor Authentication (2FA):** Secures all accounts using bcrypt password hashing paired with 6-digit Time-based One-Time Passwords (OTP) delivered via Gmail TLS SMTP.
- **Role-Based Access Control (RBAC):** Strict separation of privileges between **Administrators** (user provisioning, external database registration, global PDF access delegation) and **Normal Users** (personal document upload, granted document querying, database selection).
- **University Examination Marks-Based Scaling:** Automatically detects target marks in user questions (2, 3, 5, 7, 8 marks) and dynamically adapts response length, structural depth, and academic formatting (40 to 250 words).
- **Strict Anti-Hallucination Guardrails:** If document context is missing or insufficient, DocuMind strictly outputs:  
  `"I could not find sufficient information in the available documents to answer this question."`

---

## 2. Technology Stack

| Layer | Technology | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript | Native | Responsive Single Page Application (SPA), dynamic chat thread, Markdown parser, modal forms |
| **Backend Framework** | Python & FastAPI | 3.12.10 / 0.115.0 | Async ASGI REST API, session management, RAG and NL2SQL pipeline orchestration |
| **ASGI Web Server** | Uvicorn | 0.54.0 | High-performance ASGI server powering the FastAPI backend |
| **Relational Database** | PostgreSQL | 17.11 | Primary relational persistence (`rag` database): users, roles, metadata, chunk text, audit logs |
| **Vector Database** | Qdrant | 1.19.1 | Dedicated vector similarity engine storing 1024-dimensional dense vectors in collection `Newapplication` |
| **Local AI Engine** | Ollama | v0.3.0+ | Local model runtime for private, offline, high-speed LLM and embedding generation |
| **Chat / Reasoning LLM** | Llama 3.2 | 3B (llama3.2:latest) | Synthesizes academic responses, formats marks-based answers, and generates SQL queries |
| **Embedding Model** | BGE-M3 | 567M (bge-m3:latest) | Generates 1024-dimensional dense vector embeddings from document chunks and search queries |
| **PDF Extraction** | PyMuPDF (fitz) | 1.28.2 | Fast, high-fidelity text extraction and metadata parsing from PDF documents |
| **Sparse Lexical Search**| rank-bm25 | 0.2.2 | BM25Okapi scoring algorithm executing lexical keyword search over PostgreSQL chunks |
| **SQL AST Validator** | sqlglot | 30.31.0 | Parses, transpiles, and validates generated SQL to guarantee syntax correctness and read-only safety |
| **Authentication & Tokens**| python-jose & passlib | 3.5.0 / 1.7.4 | JWT token creation/verification (HTTP-only cookies) and bcrypt password hashing |
| **Encryption** | cryptography (Fernet) | 50.0.2 | Symmetric encryption protecting stored external database credentials |

---

## 3. Project Architecture

```mermaid
flowchart TD
    subgraph Client["Presentation Layer (Browser)"]
        UI["Web Frontend\n(HTML5 / CSS3 / Vanilla JS)"]
    end

    subgraph Server["Application Server (FastAPI :8000)"]
        API["FastAPI App (main.py)"]
        Auth["Auth & 2FA Service\n(JWT / Bcrypt / SMTP)"]
        Router["Pipeline Router\n(/ask vs /ask-database)"]
        NL2SQL["SQL Engine (sql_engine.py)\nSchema + AST Validator"]
        RAG["RAG Engine\n(BM25.py + RRF.py)"]
    end

    subgraph AI["AI Inference Engine (Ollama :11434)"]
        Llama["Llama 3.2 (3B Chat LLM)\nResponse & SQL Synthesis"]
        BGEM3["BGE-M3 Embedding Model\n1024-dim Dense Vectors"]
    end

    subgraph Storage["Persistence & Retrieval Layer"]
        PG[("PostgreSQL 17 (:5432)\n'rag' Database\nUsers, Chunks, Metadata")]
        Qdrant[("Qdrant Vector DB (:6333)\n'Newapplication' Collection\n1024-dim Cosine")]
        ExtDB[("External Relational DB\ne.g., Netflix Shows")]
    end

    UI <-->|"HTTP / REST / JSON\n(HTTP-only Cookies)"| API
    API --> Auth
    API --> Router
    Router -->|"Document Query"| RAG
    Router -->|"Database Query"| NL2SQL

    RAG -->|"Compute Query Vector"| BGEM3
    RAG -->|"Dense Vector Search"| Qdrant
    RAG -->|"Sparse Keyword Search"| PG
    RAG -->|"Assembled Context + Marks Prompt"| Llama

    NL2SQL -->|"Read Schema & Execute"| ExtDB
    NL2SQL -->|"Generate SQL & Explanation"| Llama

    Auth -->|"Persist Users, OTPs, Tokens"| PG
    Auth -->|"Dispatch 6-digit OTP"| Email["User Email (Gmail TLS)"]
```

---

## 4. Admin Workflow

Administrators manage user provisioning, external database registration, and document access delegation.

```mermaid
flowchart LR
    A["1. Admin Login"] -->|"POST /auth/login\n+ Verify OTP"| B["2. Admin Dashboard"]
    B -->|"POST /admin/create-user"| C["Create User\n(Admin or Normal User)"]
    B -->|"POST /admin/databases"| D["Register External DB\n(Fernet Encrypted)"]
    B -->|"POST /admin/grant-access"| E["Grant PDF Access\n(by Email or UID)"]
    B -->|"POST /auth/logout"| F["Secure Logout\n(Revoke Tokens)"]
```

1. **Login & 2FA:** Administrator submits email and password via `POST /auth/login`, receives a 6-digit OTP via email, and completes authentication via `POST /auth/verify-otp`.
2. **User Creation (`POST /admin/create-user`):** Admin directly provisions new accounts by specifying email, initial password, and role (`role_id: 1` for Admin, `role_id: 2` for Normal User).
3. **Database Registration (`POST /admin/databases`):** Admin registers external PostgreSQL databases by supplying hostname, port, database name, username, and password. The password is automatically encrypted using Fernet symmetric encryption before storing in `registered_databases`.
4. **PDF Access Delegation (`POST /admin/grant-access`):** Admin reviews uploaded documents (`GET /admin/documents`) and grants specific users access to any PDF by providing the document ID and user email/UID.
5. **Role Modification (`PUT /admin/assign-role`):** Admin can reassign existing user roles dynamically.

---

## 5. User Workflow

Normal users interact with their own documents, administrator-granted files, and registered databases.

```mermaid
flowchart TD
    U1["1. User Login"] -->|"Email + Password"| U2["2. Email OTP Verification"]
    U2 -->|"access_token Cookie"| U3["3. Normal User Dashboard"]
    U3 -->|"POST /upload"| U4["Upload PDF Document"]
    U3 -->|"GET /documents/accessible"| U5["Select Document (Self or Granted)"]
    U3 -->|"GET /databases/accessible"| U6["Select External Database"]
    U5 --> U7["Enter Question + Marks"]
    U6 --> U7
    U7 -->|"POST /ask or /ask-database"| U8["DocuMind Assistant Chat Response"]
    U3 -->|"POST /auth/logout"| U9["Logout"]
```

1. **Login & OTP:** User authenticates via credentials and verifies their 6-digit email OTP.
2. **Forgot Password (`POST /auth/forgot-password/*`):** Self-service recovery flow allows users to request an email OTP, verify the OTP to obtain a single-use reset token, and set a new password.
3. **Document Ingestion (`POST /upload`):** User uploads a PDF. The backend immediately extracts text, generates chunks, computes embeddings, and indexes the document into both Qdrant and PostgreSQL.
4. **Selector Menus:** The user selects from accessible PDFs (`GET /documents/accessible`) or registered databases (`GET /databases/accessible`).
5. **Question Answering:** User enters a question in the fixed bottom input bar. The frontend automatically routes document questions to `/ask` and database queries to `/ask-database`.
6. **Unified Single-Sink Display:** Answers render exclusively inside the **DocuMind Assistant** chat bubble, complete with Markdown headings, lists, tables, and expandable SQL query accordions.

---

## 6. RAG Workflow

The Document RAG pipeline operates in two distinct phases: **Ingestion** and **Retrieval / Generation**.

```mermaid
flowchart TD
    subgraph Ingestion["Document Ingestion Phase"]
        P1["PDF Upload (POST /upload)"] --> P2["PyMuPDF (fitz) Text Extraction"]
        P2 --> P3["Sliding Window Chunking\n(500 chars, 100 overlap)"]
        P3 --> P4["Compute Dense Embeddings\n(Ollama BGE-M3 : 1024-dim)"]
        P4 --> P5a[("Store Vectors in Qdrant\nCollection: Newapplication")]
        P4 --> P5b[("Store Chunks in PostgreSQL\nTable: chunks")]
    end

    subgraph Retrieval["Retrieval & Generation Phase"]
        Q1["User Question (POST /ask)"] --> Q2["Marks Parser (extract_marks)"]
        Q1 --> Q3a["Ollama BGE-M3 Query Embedding"]
        Q3a --> Q4a["Qdrant Exact Cosine Search\n(Top 20 Points with pdf_id Filter)"]
        Q1 --> Q3b["PostgreSQL BM25 Keyword Search\n(Top 20 Lexical Matches)"]
        Q4a --> Q5["Reciprocal Rank Fusion (RRF.py)\nRRF_score = 1 / (60 + rank)\nTop 8 Fused Chunks"]
        Q3b --> Q5
        Q5 --> Q6["Context Assembly + Marks Guidance Blueprint"]
        Q2 --> Q6
        Q6 --> Q7["Llama 3.2 (3B) Inference\n(temp=0.1, seed=42)"]
        Q7 --> Q8["Render Academic Answer in Chat Bubble"]
    end
```

### Marks-Based Answer Scaling Rules
When a user specifies marks in their question, DocuMind calibrates the prompt blueprint:
- **2 Marks:** 40–60 words (concise definition in 2–3 sentences; no subheadings or filler).
- **3 Marks:** 60–90 words (crisp definition + 2–3 focused technical bullet points).
- **5 Marks:** 110–150 words (structured overview + 4-step algorithm summary + formula).
- **7 Marks:** 180–220 words (Introduction & Aim, Core Representation, Algorithm Steps, Significance & Formula).
- **8 Marks:** 200–250 words (extensive university response with architecture, working flow, and technical details).
- **Default (no marks):** Proportional academic depth based on technical complexity (~80–140 words).

---

## 7. Text-to-SQL Workflow

```mermaid
flowchart LR
    S1["1. Select DB & Ask Question\n(POST /ask-database)"] --> S2["2. Decrypt DB Password\n(Fernet Key)"]
    S2 --> S3["3. Extract Live Schema\n(information_schema)"]
    S3 --> S4["4. Prompt Llama 3.2\n(Generate SQL SELECT)"]
    S4 --> S5["5. AST Safety Validation\n(sqlglot: block non-SELECT)"]
    S5 --> S6["6. Execute Query\n(LIMIT 100 on target DB)"]
    S6 --> S7["7. Llama 3.2 Synthesizes NL Explanation"]
    S7 --> S8["8. Display Answer + Expandable SQL Query"]
```

1. **Credential Retrieval:** The backend fetches target database details from `registered_databases` and decrypts the password using `FERNET_KEY`.
2. **Schema Introspection:** Automatically inspects target tables, column names, and data types via `information_schema.columns`.
3. **SQL Generation:** Schema definition and user question are passed to Llama 3.2 with strict PostgreSQL SQL generation prompts.
4. **AST Safety Guardrail:** Parsed via `sqlglot`. Only read-only `SELECT` statements are permitted. Destructive statements (`DROP`, `DELETE`, `INSERT`, `UPDATE`, `ALTER`, `TRUNCATE`, `GRANT`) are rejected immediately.
5. **Execution & Explanation:** The query runs against the target database with a `LIMIT 100` ceiling. The resulting rows are summarized by Llama 3.2 into plain English, and the UI displays both the natural language answer and the generated SQL query in an expandable accordion.

---

## 8. Database Structure

### PostgreSQL Relational Schema (`rag` database)

| Table Name | Primary Columns | Purpose |
| :--- | :--- | :--- |
| **`users`** | `uid` (PK), `role_id` (FK), `email` (UQ), `password` | User identity credentials with bcrypt password hash. |
| **`roles`** | `role_id` (PK), `role_name` | Role definitions (`1 = admin`, `2 = user`). |
| **`documents`** | `pdf_id` (PK), `filename`, `pdf_path`, `uploaded_by` (FK), `uploaded_at`, `role_id` | Metadata catalog for all uploaded PDF documents. |
| **`chunks`** | `chunk_id` (PK), `pdf_id` (FK), `chunk_number`, `chunk_text` | Text segments (500 chars) used for BM25 search and context. |
| **`user_access`** | `access_id` (PK), `pdf_id` (FK), `uid` (FK), `granted_by` (FK), `granted_at` | PDF access delegation records granted by administrators. |
| **`registered_databases`** | `database_id` (PK, UUID), `database_name`, `host`, `port`, `db_name`, `db_username`, `encrypted_password`, `is_active` | Connection specifications for external SQL databases with Fernet-encrypted passwords. |
| **`database_user_access`** | `access_id` (PK), `database_id` (FK), `uid` (FK), `granted_by`, `granted_at` | Database access permissions delegated to normal users. |
| **`questions`** | `question_id` (PK), `uid`, `pdf_id`, `question`, `answer`, `asked_at` | Audit log recording questions asked and answers generated. |
| **`login_otps`** | `email`, `otp_hash`, `expires_at`, `attempts`, `created_at` | SHA-256 hashed 6-digit login OTPs with 10-minute expiry. |
| **`password_reset_otps`** | `email`, `otp_hash`, `reset_token`, `expires_at`, `attempts` | SHA-256 hashed OTPs and temporary password reset tokens. |
| **`refresh_tokens`** | `token_id` (PK), `uid` (FK), `token_hash`, `expires_at`, `revoked` | Hashed 7-day JWT refresh tokens for secure session renewal. |

### Qdrant Vector Storage (`Newapplication` collection)
- **Vectors:** 1024-dimensional dense vectors generated by `bge-m3`.
- **Distance Metric:** Cosine similarity.
- **Search Parameters:** `exact=True` for high-recall accuracy.
- **Payload Schema:** `chunk_id` (int), `pdf_id` (int), `chunk_number` (int), and `text` (string).
- **Access Filter:** Filtered on `pdf_id` to enforce user document permissions directly inside the vector engine.

---

## 9. Installation and Setup

### Prerequisites
1. **Windows 10 / 11 (64-bit)**
2. **Python 3.12 (64-bit):** [python.org](https://www.python.org/) (ensure *"Add Python to PATH"* is checked during installation).
3. **PostgreSQL 17:** [enterprisedb.com](https://www.enterprisedb.com/downloads/postgres-postgresql-downloads) (running on port `5432`).
4. **Qdrant Vector Database:** Running via Docker or standalone executable on port `6333`.
5. **Ollama:** Installed from [ollama.ai](https://ollama.ai).

### Step 1: Clone Repository & Create Virtual Environment
Open **Windows PowerShell** as Administrator or regular user:
```powershell
# Navigate to the project root directory
Set-Location -Path "c:\Users\ASUS\OneDrive\Desktop\SC_file upload"

# Create Python 3.12 virtual environment
python -m venv venv

# Set execution policy if script activation is restricted
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser -Force

# Activate the virtual environment
.\venv\Scripts\Activate.ps1

# Verify Python version
python -V   # Must output Python 3.12.x
```

### Step 2: Install Project Dependencies
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Step 3: Configure PostgreSQL
Open `psql` command line tool and create the `rag` database:
```sql
psql -U postgres -h localhost -p 5432
CREATE DATABASE rag;
\c rag
```
*(The application automatically connects and creates tables or uses the existing schema).*

### Step 4: Start Qdrant Vector Database
Using **Docker Desktop**:
```powershell
docker run -d --name documind-qdrant -p 6333:6333 -p 6334:6334 `
  -v ${PWD}/qdrant_storage:/qdrant/storage:z `
  qdrant/qdrant
```
*Or verify that your local Qdrant executable is running on `http://localhost:6333`.*

### Step 5: Pull Required AI Models in Ollama
Ensure the Ollama application is running in your Windows system tray, then execute:
```powershell
# Pull the 1024-dim dense embedding model
ollama pull bge-m3

# Pull the 3B reasoning & chat model
ollama pull llama3.2

# Verify models are ready
ollama list
```

---

## 10. Environment Variables

Create or verify the `.env` file in the project root directory (`c:\Users\ASUS\OneDrive\Desktop\SC_file upload\.env`). Use the safe template below:

```ini
# PostgreSQL Database Connection
DB_NAME=rag
DB_USER=postgres
DB_PASS=YourPostgresPasswordHere
DB_HOST=localhost
DB_PORT=5432

# JWT Authentication Security
SECRET_KEY=YourCryptographicallySecureRandomSecretKeyHere
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# External Database Password Encryption (Fernet Key)
FERNET_KEY=YourBase64FernetKeyHere=

# Gmail SMTP TLS Configuration for 2FA OTP Delivery
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_EMAIL=your_email@gmail.com
SMTP_PASSWORD=your_16_character_google_app_password

# Vector Database Endpoint
QDRANT_URL=http://localhost:6333
```

> [!IMPORTANT]
> - Never commit your `.env` file or expose real passwords or Gmail app passwords to version control.
> - For `FERNET_KEY`, generate a valid key using: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.

---

## 11. How to Run

Launch the application services using two separate Windows PowerShell terminal windows:

### Terminal 1: Start FastAPI Backend
```powershell
Set-Location -Path "c:\Users\ASUS\OneDrive\Desktop\SC_file upload"
.\venv\Scripts\Activate.ps1
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```
*Backend will start on `http://localhost:8000` with automatic live-reloading enabled.*

### Terminal 2: Start Frontend Web Server
```powershell
Set-Location -Path "c:\Users\ASUS\OneDrive\Desktop\SC_file upload"
python -m http.server 5500
```
*Frontend interface is served on `http://localhost:5500`.*

### Local Access URLs
- **DocuMind Web Dashboard:** [http://localhost:5500/Pages/index.html](http://localhost:5500/Pages/index.html)
- **FastAPI Interactive API Docs (Swagger):** [http://localhost:8000/docs](http://localhost:8000/docs)
- **FastAPI Alternative API Specs (ReDoc):** [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **Qdrant Vector Dashboard:** [http://localhost:6333/dashboard](http://localhost:6333/dashboard)

---

## 12. API Overview

| Method | Endpoint | Access Level | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Public | System health check confirming backend status. |
| `GET` | `/auth/me` | Authenticated | Retrieves current user profile, email, and assigned role. |
| `POST` | `/auth/signup` | Public | Self-registration endpoint for new users (`role_id: 2`). |
| `POST` | `/auth/login` | Public | Validates credentials and dispatches 6-digit 2FA login OTP to email. |
| `POST` | `/auth/verify-otp` | Public | Validates OTP and sets HTTP-only `access_token` and `refresh_token` cookies. |
| `POST` | `/auth/logout` | Authenticated | Revokes refresh tokens in PostgreSQL and deletes browser auth cookies. |
| `POST` | `/auth/forgot-password/request-otp` | Public | Sends a 6-digit password reset OTP to the user's email. |
| `POST` | `/auth/forgot-password/verify-otp` | Public | Validates reset OTP and issues a single-use password reset token. |
| `POST` | `/auth/forgot-password/reset-password`| Public | Resets user password using the verified reset token. |
| `POST` | `/admin/create-user` | Admin Only | Direct user creation with designated role (`role_id: 1` or `2`). |
| `PUT` | `/admin/assign-role` | Admin Only | Reassigns user role between Admin and Normal User. |
| `GET` | `/admin/documents` | Admin Only | Lists all uploaded PDF documents across the system with metadata. |
| `POST` | `/admin/grant-access` | Admin Only | Delegates document access rights to a specific user by email or UID. |
| `POST` | `/admin/databases` | Admin Only | Registers an external SQL database with Fernet password encryption. |
| `GET` | `/documents/accessible` | Authenticated | Lists all PDFs uploaded by or explicitly granted to the active user. |
| `GET` | `/databases/accessible` | Authenticated | Lists all registered external SQL databases accessible for querying. |
| `POST` | `/upload` | Authenticated | Ingests PDF, chunks text, generates BGE-M3 embeddings, and stores in Qdrant & DB. |
| `POST` | `/ask` | Authenticated | Executes Hybrid RAG search (Qdrant + BM25 + RRF) with marks-scaled answering. |
| `POST` | `/ask-database` | Authenticated | Executes Natural Language to SQL query with live schema extraction & AST validation. |

---

## 13. Basic Troubleshooting

- **PostgreSQL Connection Refused (`500 Internal Server Error`):**
  - Verify PostgreSQL service is active in PowerShell: `Get-Service postgresql*`.
  - Confirm `DB_PASS` and `DB_PORT` in `.env` match your local PostgreSQL configuration.
  - Verify `rag` database exists by connecting via `psql -U postgres -c "SELECT current_database();"`.
- **Qdrant Vector Database Unreachable:**
  - Check if Docker container is running: `docker ps`.
  - Test health check endpoint in browser or terminal: `curl http://localhost:6333/healthz`.
  - Restart container if stopped: `docker restart documind-qdrant`.
- **Ollama Models Missing or Offline:**
  - Verify Ollama daemon is running in the Windows system tray.
  - Test models in PowerShell: `ollama run llama3.2 "hello"` and `ollama list`.
  - Re-pull models if missing: `ollama pull bge-m3` and `ollama pull llama3.2`.
- **SMTP Email OTP Not Received:**
  - Ensure 2-Step Verification is active on the sending Gmail account.
  - Create and use a dedicated 16-character **Google App Password** instead of your primary Gmail password.
  - Verify `SMTP_HOST=smtp.gmail.com` and `SMTP_PORT=587` in `.env`.
- **CORS / Session Authentication Dropping:**
  - Ensure the frontend is accessed from `http://localhost:5500` (which is whitelisted in `main.py` CORS origins).
  - Check that browser permits third-party or local HTTP-only session cookies.
