# PlamMind — Assignment

A conversational Retrieval-Augmented Generation (RAG) backend built with **FastAPI, Qdrant, Redis, SQLite, and Google Gemini**.

PlamMind allows users to upload documents, ask questions about their contents, maintain conversational context across multiple messages, and book interviews through a conversational interface.

## Features

- **Document ingestion:** Upload PDF and TXT documents.
- **Text extraction:** Extract text from uploaded documents.
- **Multiple chunking strategies:** Supports fixed-size and recursive text splitting.
- **Semantic search:** Generate embeddings using Sentence Transformers and store them in Qdrant.
- **Custom RAG pipeline:** Retrieve relevant document chunks and construct prompts manually.
- **Conversational memory:** Maintain conversation history using Redis.
- **Context-aware retrieval:** Rewrite follow-up questions into standalone queries before retrieval.
- **Interview booking:** Collect name, email, date, and time through natural conversation.
- **Booking persistence:** Store confirmed interview bookings and document metadata in SQLite.
- **Session management:** Keep conversations and pending bookings separate using session IDs.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend development |
| FastAPI | REST API framework |
| Qdrant | Vector database |
| Sentence Transformers | Text embeddings |
| all-MiniLM-L6-v2 | Embedding model |
| Google Gemini | LLM inference |
| Redis | Conversational memory and temporary booking state |
| SQLite | Document metadata and interview bookings |
| SQLAlchemy | Database ORM |
| PyMuPDF | PDF text extraction |
| LangChain Text Splitters | Document chunking |

## Architecture

```text
                  Client
                    |
                    v
                 FastAPI
                    |
          +---------+---------+
          |                   |
          v                   v
      POST /upload        POST /chat
          |                   |
          v                   v
   Document Processing   Intent Detection
          |                   |
          v             +-----+------+
   Text Chunking         |            |
          |              v            v
          v           Booking        RAG
   Embedding Model       |            |
          |              v            v
          v           Redis       Query Rewrite
       Qdrant             |            |
          |              v            v
          v           SQLite      Qdrant Search
       SQLite                         |
                                      v
                                Gemini Response
                                      |
                                      v
                                    Redis
```

### Storage responsibilities

- **Qdrant:** Stores document embeddings and associated chunk metadata.
- **Redis:** Stores conversation history and temporary booking information.
- **SQLite:** Stores document metadata and confirmed interview bookings.

## Project Structure

```text
backend/
│
├── app/
│   ├── main.py
│   ├── routers/
│   │   ├── upload.py
│   │   └── chat.py
│   ├── services/
│   │   ├── document_preprocessor.py
│   │   ├── embedding.py
│   │   ├── vector_store.py
│   │   ├── rag.py
│   │   └── memory.py
│   ├── database/
│   │   ├── connection.py
│   │   └── models.py
│   └── schemas/
│       └── chat.py
│
├── requirements.txt
└── README.md
```

*Adjust the structure above to match the actual project files.*

## Installation and Setup

### 1. Clone the repository

```bash
git clone <repository-url>
cd <repository-directory>
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Make sure your configured Gemini model is available to your API key.

### 4. Start Qdrant and Redis

Run Qdrant:

```bash
docker run -d --name qdrant -p 6333:6333 -p 6334:6334 qdrant/qdrant
```

Run Redis:

```bash
docker run -d --name redis -p 6379:6379 redis:latest
```

If the containers already exist:

```bash
docker start qdrant
docker start redis
```

Service addresses:

- Qdrant: `http://localhost:6333`
- Redis: `localhost:6379`

### 5. Run the application

From the backend directory:

```bash
uvicorn app.main:app --reload
```

The API is available at:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

**http://127.0.0.1:8000/docs**

---

# Usage Examples

The following examples demonstrate how to upload documents, ask questions, maintain conversation context, and book interviews.

## 1. Uploading Documents

PlamMind supports PDF and TXT documents.

For example, create a file named `company_info.txt` containing:

```text
Company Name: TechNova

TechNova is a software development company
specializing in artificial intelligence,
machine learning, and web application development.

The company is located in Kathmandu, Nepal.

The interview process consists of two rounds:
1. Technical interview
2. Final interview

Each interview lasts approximately 45 minutes.
```

### Upload using fixed-size chunking

```bash
curl -X POST "http://127.0.0.1:8000/upload" \
  -F "file=@company_info.txt" \
  -F "strategy=fixed"
```

### Upload using recursive chunking

```bash
curl -X POST "http://127.0.0.1:8000/upload" \
  -F "file=@company_info.txt" \
  -F "strategy=recursive"
```

### Upload a PDF document

```bash
curl -X POST "http://127.0.0.1:8000/upload" \
  -F "file=@company_document.pdf" \
  -F "strategy=recursive"
```

The ingestion pipeline:

1. Extracts text from the document.
2. Splits the text into chunks.
3. Generates vector embeddings.
4. Stores the embeddings and chunk metadata in Qdrant.
5. Stores document metadata in SQLite.

## 2. Asking Questions About Uploaded Documents

After uploading a document, use the `/chat` endpoint to ask questions about its contents.

**Endpoint:** `POST /chat`

Example request:

```json
{
  "session_id": "demo-session-1",
  "message": "What does TechNova specialize in?"
}
```

Example response:

```json
{
  "response": "TechNova specializes in artificial intelligence, machine learning, and web application development."
}
```

*Responses are generated by the LLM and may vary.*

### More example questions

Try asking the following questions after uploading `company_info.txt`:

| Question | Expected information |
|---|---|
| What is the company's name? | TechNova |
| Where is the company located? | Kathmandu, Nepal |
| What does the company specialize in? | AI, ML, and web development |
| How many interview rounds are there? | Two |
| How long does each interview last? | 45 minutes |
| What are the interview rounds? | Technical and final interviews |

### Asking follow-up questions

PlamMind maintains conversation history using Redis, allowing follow-up questions to use previous conversational context.

Use the **same session ID** for every message in a conversation.

First request:

```json
{
  "session_id": "demo-session-1",
  "message": "What does TechNova specialize in?"
}
```

Follow-up request:

```json
{
  "session_id": "demo-session-1",
  "message": "Where is it located?"
}
```

Another follow-up:

```json
{
  "session_id": "demo-session-1",
  "message": "How long does each interview last?"
}
```

The system uses the conversation history to understand references such as "it", "they", and "those" when rewriting retrieval queries.

### Asking questions outside the document

You can also test how the system handles questions that are not covered by the uploaded documents.

For example:

```json
{
  "session_id": "demo-session-1",
  "message": "What is the company's annual revenue?"
}
```

If the uploaded document does not contain this information, the assistant should indicate that it cannot find the answer in the provided context rather than inventing information.

## 3. Interview Booking

Interview booking is integrated into the `/chat` endpoint. No separate booking endpoint is required.

The system detects booking intent and collects the required information conversationally.

### Starting a booking

Request:

```json
{
  "session_id": "booking-session-1",
  "message": "I would like to book an interview."
}
```

The assistant asks for the required booking details.

### Example conversation

**User:**

```text
My name is Sam and my email is sam@example.com.
```

**Assistant:**

```text
Could you also provide your date and time?
```

**User:**

```text
I would prefer 2027-01-10 at 14:30.
```

**Assistant:**

```text
Please review your interview booking:

Name: Sam
Email: sam@example.com
Date: 2027-01-10
Time: 14:30

Would you like to confirm?
```

**User:**

```text
Yes, confirm.
```

**Assistant:**

```text
Your interview booking has been confirmed!
```

After confirmation, the booking is persisted in SQLite and the temporary booking state is removed from Redis.

### Cancelling a booking

A pending booking can also be cancelled:

```json
{
  "session_id": "booking-session-1",
  "message": "Cancel my booking."
}
```

The assistant should cancel the pending booking without inserting it into the bookings table.

### Booking validation

The system validates:

- Email address format.
- Date format (`YYYY-MM-DD`).
- Future dates.
- Time format (`HH:MM`).

Incomplete or invalid information is requested again before confirmation.

## API Reference

### `POST /upload`

Uploads and processes a PDF or TXT document.

| Parameter | Type | Description |
|---|---|---|
| file | File | PDF or TXT document |
| strategy | String | `fixed` or `recursive` |

### `POST /chat`

Handles RAG queries, follow-up questions, and interview bookings.

Request body:

```json
{
  "session_id": "user-session-001",
  "message": "Your message here"
}
```

| Parameter | Type | Description |
|---|---|---|
| session_id | String | Unique conversation identifier |
| message | String | User's message |

## Testing

Swagger UI provides an interactive way to test the application without requiring a frontend.

Open:

**http://127.0.0.1:8000/docs**

Recommended test cases:

- Upload TXT and PDF documents.
- Test both chunking strategies.
- Ask questions answered by uploaded documents.
- Ask follow-up questions using the same session ID.
- Ask questions unrelated to uploaded documents.
- Start and complete an interview booking.
- Test invalid emails and dates.
- Test booking cancellation.
- Test multiple independent session IDs.

## Notes and Limitations

- The embedding model is `all-MiniLM-L6-v2`, producing 384-dimensional vectors.
- Scanned PDFs requiring OCR are not currently supported.
- Redis stores temporary booking state and conversation history with expiration.
- Only confirmed bookings are persisted in SQLite.
- Gemini API access is required for LLM-based functionality.
- Qdrant and Redis must be running before the application can use them.

## Future Improvements

- Add OCR support for scanned documents.
- Implement document deletion and re-indexing.
- Improve retrieval with score thresholds and reranking.
- Implement interview availability checks.
- Add automated unit and integration tests.
- Add Docker Compose for managing the entire application stack.

---

**PlamMind** — A conversational document retrieval and interview booking backend.