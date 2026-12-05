# Interview Questions Application

## Project overview

The Interview Questions Application turns a user-provided PDF into a structured interview-practice set. It extracts the document text, asks a Groq language model to generate questions, builds a temporary FAISS vector index from the PDF content, and uses retrieval-augmented generation (RAG) to answer each question. FastAPI coordinates the backend, Jinja2 serves the workspace page, and browser JavaScript uploads the PDF and receives live progress and results.

The application does not use a database. Uploaded PDFs are written to local disk, while generated questions, answers, and the FAISS index exist in memory during the request. The browser handles CSV export and PDF printing.

## What users get

- Upload a PDF and see its page count and preview.
- Follow the document processing stages as they happen.
- Review generated questions and answers beside the source document.
- Use Study Mode, reveal/collapse controls, and per-question copy actions.
- Download the question set as CSV or use the browser print dialog to save it as PDF.

## Architecture at a glance

| Layer | Technology | Responsibility |
|---|---|---|
| Browser workspace | HTML, CSS, JavaScript | Selects or drops a PDF, calls the API, reads streamed events, displays Q&A, and exports results. |
| Web/API server | FastAPI, Uvicorn | Serves the page and PDFs, validates uploads, starts generation, and streams progress/results. |
| Page rendering | Jinja2 | Renders `templates/index.html` for the home route. |
| PDF processing | `pypdf`, LangChain `PyPDFLoader` | Validates PDFs and extracts page text. |
| Chunking and question chain | LangChain text splitters and summarize/refine chain | Divides text and asks the question-generation model to create a question bank. |
| Question and answer generation | Groq through `ChatGroq` | Generates questions and answers using `openai/gpt-oss-120b`. |
| Embeddings and retrieval | Google Generative AI embeddings, FAISS, LangChain `RetrievalQA` | Embeds PDF chunks, retrieves relevant context, and supplies that context for each answer. |
| Configuration | `.env`, `python-dotenv` | Provides model API keys to the backend without putting key values in source code. |

## Repository map

```text
.
|-- app.py
|-- requirements.txt
|-- setup.py
|-- README.md
|-- src/
|   |-- __init__.py
|   |-- helper.py
|   |-- prompt.py
|   `-- question_parser.py
|-- templates/
|   `-- index.html
|-- tests/
|   `-- test_question_parser.py
|-- data/
|   |-- SDG.pdf
|   `-- stats.pdf
|-- research/
|   `-- expriment.ipynb
|-- static/
|   |-- docs/
|   |-- uploads/       # Created/used for uploaded PDFs
|   `-- output/        # Contains an older QA.csv output
|-- .vscode/
|   `-- settings.json
`-- Generative_AI_Project.egg-info/  # Generated package metadata
```

### Application source files

| File | Contents and responsibility | Interaction with other files |
|---|---|---|
| [`app.py`](./app.py) | Creates the FastAPI application, mounts static and upload folders, renders the home page, validates and stores uploaded PDFs, and exposes the upload and streaming endpoints. It also calls `get_qa_pairs` and runs the synchronous LangChain pipeline in a worker thread so the async server can stream events. | Calls `src.helper.llm_pipeline`; renders `templates/index.html`; uses `pypdf` and `aiofiles`; serves saved files from `static/uploads`. |
| [`src/helper.py`](./src/helper.py) | Implements PDF text extraction, token chunking, question generation, embeddings, vector-store creation, and answer-chain setup. It reports processing stages through an optional callback. | Uses the prompts from `src/prompt.py`, the parser from `src/question_parser.py`, and the LangChain/Groq/Google/FAISS integrations. `app.py` calls `llm_pipeline`. |
| [`src/prompt.py`](./src/prompt.py) | Defines the question-generation and refinement prompt templates. They request topic-grouped Markdown tables with question type labels such as MC, T/F, SA, FIB, and CODE. | `src/helper.py` passes these templates to LangChain's summarize/refine question-generation chain. |
| [`src/question_parser.py`](./src/question_parser.py) | Extracts question text from the model's Markdown tables, falls back to typed or numbered plain-text questions, cleans formatting, and removes duplicates. | Called by `src/helper.py` after question generation and before vector-store/answer generation. |
| [`src/__init__.py`](./src/__init__.py) | Marks `src` as a Python package so its modules can be imported as `src.helper`, `src.prompt`, and `src.question_parser`. | Used by Python's package import system. |
| [`templates/index.html`](./templates/index.html) | Contains the browser workspace markup, styling, and JavaScript for uploading PDFs, reading the server event stream, showing the pipeline, displaying Q&A, controlling the viewer, and exporting results. | Rendered by the `/` route in `app.py`; calls `/upload` and `/stream`; loads the PDF from the URL returned by `/upload`. |
| [`tests/test_question_parser.py`](./tests/test_question_parser.py) | Unit tests for Markdown-table parsing, plain-text fallback, duplicate removal, and output with no questions. | Tests `parse_questions` in `src/question_parser.py` without calling external model APIs. |

### Configuration, data, and generated files

| Path | Purpose |
|---|---|
| [`requirements.txt`](./requirements.txt) | Lists Python packages used by the project and includes `-e .` to install the local package in editable mode. |
| [`setup.py`](./setup.py) | Setuptools package metadata and package discovery. Its `install_requires` is currently empty; dependencies are declared in `requirements.txt`. |
| `.env` | Local API-key configuration. The backend expects `GROQ_API_KEY` and `GOOGLE_API_KEY`. Keep real values private; never paste or commit them. |
| [`.vscode/settings.json`](./.vscode/settings.json) | VS Code setting that enables loading environment variables from an environment file in the terminal. |
| [`data/`](./data/) | Example source PDFs, including `SDG.pdf` and `stats.pdf`. |
| [`static/docs/`](./static/docs/) | Existing document assets and sample/older files. New uploads use `static/uploads/`, not this folder. |
| [`static/uploads/`](./static/uploads/) | Runtime upload storage. `app.py` creates this folder if needed and saves PDFs using generated hexadecimal filenames. Files are not automatically deleted. |
| [`static/output/QA.csv`](./static/output/QA.csv) | Existing CSV artifact from an earlier workflow. The current backend does not write this file; current CSV export happens in the browser. |
| [`research/expriment.ipynb`](./research/expriment.ipynb) | Notebook prototype showing PDF loading, text concatenation, chunking, prompt-chain question generation, Google embeddings, and FAISS creation using `data/SDG.pdf`. It is an experiment, not part of the FastAPI request path. |
| [`Generative_AI_Project.egg-info/`](./Generative_AI_Project.egg-info/) | Generated distribution metadata created by packaging/install commands. It is not the source of the runtime pipeline. |

## Complete project diagram

```mermaid
flowchart LR
    User([User])

    subgraph Browser["Browser: templates/index.html"]
        UI["Upload workspace<br/>PDF viewer, pipeline, Q&A cards"]
        Export["CSV download<br/>Print / Save as PDF"]
    end

    subgraph API["FastAPI: app.py"]
        Root["GET /<br/>Jinja2 renders page"]
        Upload["POST /upload<br/>validate and count pages"]
        Stream["POST /stream<br/>SSE response"]
        Worker["asyncio.to_thread<br/>get_qa_pairs"]
        Events["asyncio.Queue<br/>stage / result events"]
    end

    subgraph Files["Local project files"]
        StoredPDF["static/uploads/<br/>generated-id.pdf"]
        StaticRoute["GET /uploads/{id}<br/>PDF preview"]
        Env[".env<br/>GROQ_API_KEY<br/>GOOGLE_API_KEY"]
        Samples["data/ and static/docs/<br/>sample/reference PDFs"]
        OldCSV["static/output/QA.csv<br/>legacy artifact"]
    end

    subgraph Pipeline["Processing: src/helper.py"]
        Loader["PyPDFLoader<br/>extract page text"]
        Splitter["TokenTextSplitter<br/>question + answer chunks"]
        QuestionChain["LangChain refine chain"]
        Prompts["src/prompt.py<br/>question/refine templates"]
        Parser["src/question_parser.py<br/>parse and deduplicate"]
        Embed["GoogleGenerativeAIEmbeddings<br/>gemini-embedding-001"]
        Index["FAISS<br/>in-memory vector index"]
        RAG["RetrievalQA<br/>retrieve context per question"]
        QA["Question + answer pairs"]
    end

    GroqQ["Groq ChatGroq<br/>openai/gpt-oss-120b"]
    GroqA["Groq ChatGroq<br/>openai/gpt-oss-120b"]

    User --> UI
    UI -->|"FormData: pdf_file"| Upload
    Root --> UI
    Upload -->|"validate with pypdf;<br/>save generated ID"| StoredPDF
    Upload -->|"JSON: file_id, page_count,<br/>filename, pdf_url"| UI
    StoredPDF --> StaticRoute
    StaticRoute -->|"PDF bytes"| UI

    UI -->|"FormData: file_id"| Stream
    Stream --> Worker
    Worker --> Loader
    StoredPDF --> Loader
    Loader --> Splitter
    Splitter --> QuestionChain
    Prompts --> QuestionChain
    QuestionChain --> GroqQ
    GroqQ -->|"Markdown question bank"| Parser
    Parser -->|"parsed questions"| RAG

    Splitter -->|"answer-context chunks"| Embed
    Env -. "credentials" .-> GroqQ
    Env -. "credentials" .-> GroqA
    Env -. "credentials" .-> Embed
    Embed --> Index
    Index -->|"relevant context"| RAG
    RAG --> GroqA
    GroqA --> QA

    Worker -. "stage callback" .-> Events
    Events -->|"progress SSE events"| Stream
    QA -->|"complete SSE event"| Stream
    Stream -->|"progress + final qa_pairs"| UI
    UI --> Export

    Samples -. "manual upload only;<br/>not auto-processed" .-> UI
    OldCSV -. "not written by current backend" .-> UI

    subgraph Support["Project support"]
        Tests["tests/test_question_parser.py"]
        Notebook["research/expriment.ipynb"]
        Data["data/SDG.pdf and data/stats.pdf"]
        Deps["requirements.txt + setup.py"]
    end
    Tests -. "tests parser" .-> Parser
    Notebook -. "prototype uses" .-> Data
    Deps -. "install Python stack" .-> API
```

The notebook, sample/reference PDFs, tests, and packaging files support development but are not part of the production request path. The current backend creates its FAISS index in memory for each generation; it does not read the legacy `QA.csv` file.

### Step-by-step processing

1. **Render the workspace:** `GET /` returns `templates/index.html` through Jinja2.
2. **Upload and inspect the PDF:** The browser sends the file to `POST /upload`. FastAPI checks for a PDF header, uses `pypdf` to read it and count pages, rejects unreadable or encrypted PDFs, then writes it under a random ID in `static/uploads/`.
3. **Preview the source:** The upload response includes `pdf_url`, which the browser opens in an iframe. `/uploads/{file_id}` is served from the dedicated upload directory.
4. **Start generation:** The browser sends the returned `file_id` to `POST /stream`. The backend validates the ID and confirms that the corresponding file exists.
5. **Extract and split text:** `PyPDFLoader` extracts page text. The helper combines the page content, then uses `TokenTextSplitter` to produce:
   - Question-generation chunks: currently 10,000 tokens with 200-token overlap.
   - Answer-context chunks: currently 1,000 tokens with 100-token overlap.
6. **Generate and parse questions:** A LangChain `refine` summarize chain calls Groq using the templates in `src/prompt.py`. The returned Markdown/plain text is parsed by `src/question_parser.py`. If no questions can be parsed, generation fails rather than reporting a successful empty result.
7. **Build retrieval context:** `GoogleGenerativeAIEmbeddings` uses `gemini-embedding-001` to embed the answer-context chunks. `FAISS.from_documents` builds an in-memory vector store.
8. **Generate answers:** LangChain `RetrievalQA` retrieves relevant chunks from FAISS and calls Groq once per question. The backend collects pairs in the shape `{"question": "...", "answer": "..."}`.
9. **Return results:** The stream sends progress events while the work runs, followed by a `complete` event containing `qa_pairs`. The browser creates the result cards. CSV is created client-side; PDF export opens the browser print dialog.

## Backend and frontend contract

| Route | Request | Response and use |
|---|---|---|
| `GET /` | No body | Jinja2-rendered `templates/index.html`. |
| `POST /upload` | Multipart field `pdf_file` | JSON with `file_id`, `filename`, `page_count`, and `pdf_url`. The generated `file_id`, not the original filename, is used for storage and later processing. |
| `GET /uploads/{file_id}` | Generated PDF filename | Serves the uploaded PDF for the browser preview. |
| `POST /stream` | Multipart field `file_id` | Server-Sent Events (`text/event-stream`). `progress` events contain a `stage`; `complete` contains `qa_pairs`; `error` contains a user-facing message. Comment events are sent as keep-alives. |
| `GET /static/...` | Static asset path | Serves files from the `static/` directory. |

The progress stages are `chunking`, `generating_questions`, `building_vector_store`, and `generating_answers`. Upload progress is shown by the browser while `/upload` runs; the browser marks the workflow complete after it receives the `complete` event.

## How the technologies communicate

- **Browser to FastAPI:** JavaScript uses `fetch` with `FormData` for `/upload` and `/stream`. The first request returns JSON; the second is read incrementally as an SSE stream.
- **FastAPI to Jinja2:** The root route passes the request to Jinja2 and returns the rendered template.
- **FastAPI to the processing pipeline:** `app.py` calls `get_qa_pairs` using `asyncio.to_thread`. A callback reports stage changes from the worker thread to an `asyncio.Queue`, which the streaming response serializes as SSE events.
- **PDF to LangChain:** `PyPDFLoader` converts PDF pages into LangChain documents. `TokenTextSplitter` divides their text according to configured token sizes.
- **LangChain to Groq:** `ChatGroq` sends the question-generation and answer-generation prompts to Groq using `GROQ_API_KEY`.
- **LangChain to Google:** `GoogleGenerativeAIEmbeddings` sends text for embedding using `GOOGLE_API_KEY`.
- **FAISS to RetrievalQA:** FAISS holds the vectors in memory. The retriever selects relevant document chunks for each question, and `RetrievalQA` supplies that context to the answer-generation model.
- **Backend to browser:** SSE communicates progress and final Q&A. The browser renders questions and answers; no database or separate result service is involved.

## Setup and run

The original project setup targets Python 3.10.

```powershell
conda create -n interview python=3.10 -y
conda activate interview
python -m pip install -r requirements.txt
```

Create a local `.env` file in the project root with the required key names:

```env
GROQ_API_KEY=your_groq_api_key
GOOGLE_API_KEY=your_google_api_key
```

Do not put real keys in this README or share them in logs/screenshots. Then, from the project root:

```powershell
python app.py
```

Open [http://localhost:8080](http://localhost:8080). The API keys are used by the Python process; restart the server after changing them.

### Run the parser tests

```powershell
python -m unittest discover -s tests -v
```

These tests do not require calls to Groq or Google.

## Configuration and dependency notes

- The question and answer model is currently `openai/gpt-oss-120b` through `ChatGroq`, with temperature `0.3`.
- The embedding model is currently `gemini-embedding-001`.
- `requirements.txt` does not pin package versions. Reinstalling at a later date can therefore resolve different versions.
- The code imports `langchain-classic` and `langchain-google-genai`, but those package names are not explicitly listed in `requirements.txt`. A clean environment may depend on them arriving transitively; declare them directly if they are missing during installation.
- `langchain-huggingface` and `sentence-transformers` are listed in `requirements.txt`, but they are not used in the current `src/helper.py` pipeline.

## Operational constraints and troubleshooting

### Groq token limits

The configured question-generation chunk size is 10,000 tokens, before adding the prompt instructions and any refine-chain context. The project has received Groq errors where a request needed 10,593 tokens against an 8,000-token-per-minute limit. This can produce HTTP 413 or 429 responses even when the API key is valid. Reduce the question chunk size and overlap, and avoid sending oversized PDFs or too many chunks in one run. The answer stage also sends one Groq request per question and does not currently retry rate-limited requests.

### Empty or unexpected question output

The prompt asks for Markdown tables, but model output may vary. `question_parser.py` supports the requested table shape and a plain-text fallback. If no questions are recognized, the backend raises an error and the stream reports failure instead of returning an empty successful result.

### Upload lifecycle

PDFs are kept under `static/uploads/` and are not automatically cleaned up. The upload route uses generated IDs to avoid using user-provided filenames as storage paths. The current application has no user authentication or authorization around the static upload route; treat it as a local development application and do not upload sensitive documents to an exposed deployment.

### Packaging and testing

`setup.py` currently sets `install_requires` to an empty list. Install the project dependencies through `requirements.txt`. The automated tests currently cover the question parser; the full pipeline requires valid Groq and Google API credentials and makes external API calls.
