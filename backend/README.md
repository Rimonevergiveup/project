# Finder Backend - Final Year Project

This is the backend foundation for the Finder application, built using FastAPI, Supabase, and integrated with AI capabilities (face recognition, OCR, and description embeddings).

## Tech Stack
- **Framework**: FastAPI
- **Database / Auth / Storage**: Supabase (PostgreSQL with `pgvector`)
- **Cache**: Redis
- **AI Modules**: DeepFace (ArcFace), RetinaFace, EasyOCR, Sentence-BERT
- **Deployment**: Docker / Docker Compose

## Folder Structure

```
backend/
├── app/
│   ├── main.py                 # FastAPI Application entrypoint
│   ├── config.py               # Settings and configuration loader
│   ├── dependencies.py         # Common API dependencies
│   ├── api/                    # Routers for all endpoints
│   ├── ai/                     # AI engine wrappers and logic loaders
│   ├── background/             # Background workers and tasks
│   ├── cache/                  # Redis caching managers
│   ├── core/                   # Security, settings, exception structures
│   ├── database/               # DB connections, seeds, migrations
│   ├── docs/                   # Markdown architecture and API logs
│   ├── jobs/                   # Scheduler and scheduled cron jobs
│   ├── middleware/             # Middlewares (Auth, Error handling, Logging)
│   ├── models/                 # Database ORM models
│   ├── repositories/           # Repositories for data access layer
│   ├── schemas/                # Pydantic schemas (Request / Response validation)
│   ├── services/               # Business logic services
│   ├── tests/                  # Integration and unit tests
│   └── utils/                  # Utility helpers and image validators
├── uploads/                    # Local temporary upload directory
├── logs/                       # Local logging directory
├── Dockerfile                  # Application build configuration
├── docker-compose.yml          # Local environment orchestrator
├── requirements.txt            # Python requirements list
└── run.py                      # Local startup helper script
```

## Setup Instructions

1. Clone or navigate to the backend repository folder.
2. Copy `.env.example` to `.env` and fill in your Supabase credentials:
   ```bash
   cp .env.example .env
   ```
3. Set up a Python 3.11 virtual environment and activate it:
   ```bash
   python -m venv venv311
   # On Windows:
   venv311\Scripts\activate
   # On macOS/Linux:
   source venv311/bin/activate
   ```
4. Install requirements:
   ```bash
   pip install -r requirements.txt
   ```
5. Run the server:
   ```bash
   python run.py
   ```
6. Access the API documentation at:
   - Swagger UI: `http://localhost:8000/docs`
   - Redoc: `http://localhost:8000/redoc`
