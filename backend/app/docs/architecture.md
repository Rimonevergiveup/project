# Finder Architecture

## Layers
1. **API Layer (`app/api/`)**: Routing and request parsing.
2. **Service Layer (`app/services/`)**: Core application flow control.
3. **AI Engine Layer (`app/ai/`)**: Multi-modal processing wrappers (EasyOCR, DeepFace, Sentence-BERT).
4. **Repository Layer (`app/repositories/`)**: Abstracted interface to database access.
5. **Database Layer (`app/database/`)**: Direct SQL configurations.

## Architecture Flow Diagram
```mermaid
graph TD
  Client[Mobile/Web Client] --> API[FastAPI Routers]
  API --> Services[Business Services]
  Services --> Repositories[Data Repositories]
  Services --> AIEngines[AI Engines]
  Repositories --> PostgreSQL[(Supabase PostgreSQL)]
  AIEngines --> MLModels[Local AI Model Memory]
```
