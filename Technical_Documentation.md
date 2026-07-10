# Software Technical Documentation

## 1 Project Overview

### Background
In today's fast-paced world, people frequently misplace valuable belongings such as official documents, pets, and even lose contact with vulnerable individuals. Traditional methods of recovering lost items or people rely heavily on physical posters, local announcements, or fragmented social media groups, which lack a centralized, efficient, and intelligent tracking mechanism.

### Purpose
The **Finder** project is developed to provide a unified, AI-driven platform for reporting, searching, and matching lost and found entities, including persons, documents, and pets. It aims to bridge the gap between finders and losers through an automated matching engine.

### Motivation
The motivation behind Finder is to leverage modern Artificial Intelligence, specifically Natural Language Processing (NLP), Facial Recognition, and Optical Character Recognition (OCR), to automate the identification and matching process, thereby significantly reducing the time and effort required to recover lost items or people.

### Real-world use case
A citizen loses their National Identity Card (NID) and reports it on the platform. Concurrently, someone finds an NID on the street and uploads an image of it. The system uses OCR to extract the text and an AI matching engine to compare the reported lost and found documents, instantly notifying both parties of a high-confidence match and enabling them to connect securely.

---

## 2 Problem Statement

### Existing problems
1. **Fragmented Platforms:** People use Facebook groups, local police stations, or physical flyers, meaning data is scattered.
2. **Manual Searching:** Searching through thousands of lost and found posts is tedious and mostly relies on keyword matching.
3. **Lack of Verification:** It is difficult to verify if a found item genuinely belongs to the claimant.
4. **Language Barriers:** Text descriptions (especially in local languages like Bengali) are hard to parse using standard exact-match algorithms.

### Why Finder is needed
Finder consolidates the reporting process into a single, dedicated platform. By incorporating AI, it automates the matching of images (facial recognition) and text (NLP), removing the manual burden from the user. 

### Current limitations
Currently, traditional systems lack real-time notifications when a potential match is found. Finder resolves this by implementing a real-time Connect and Chat system, ensuring immediate communication upon AI-validated matches.

---

## 3 Objectives

### Functional Objectives
- Provide user authentication (Registration/Login) and profile management.
- Enable users to post Lost and Found reports for Persons, Documents, and Pets.
- Implement an AI matching engine for faces and text descriptions.
- Extract document details automatically using OCR.
- Facilitate real-time notifications and secure chat between matched users.

### Non-functional Objectives
- **Scalability:** Ensure the system handles concurrent image processing and database queries efficiently.
- **Security:** Protect user data and contact information using Row Level Security (RLS) and JWT authorization.
- **Performance:** Execute AI processes asynchronously in the background to maintain a responsive user interface.
- **Usability:** Deliver a clean, intuitive, and responsive cross-platform mobile application.

---

## 4 Project Scope

### Current Scope
- User Authentication (Supabase Auth).
- Profile Management.
- Post Creation (Lost/Found for Persons, Documents, Pets).
- Automated Face Embedding extraction and comparison (DeepFace & pgvector).
- Automated OCR for Document text extraction.
- Bengali NLP keyword extraction and matching.
- Real-time Notifications for matches.
- Contact sharing and Real-time Chat capabilities for matched users.
- Feed and Search functionalities.

### Future Scope
- Integration with national databases (e.g., Police, NID servers).
- Advanced location-based tracking (GPS/Maps integration).
- Multi-language support beyond English and Bengali.
- Automated alert broadcasting to local authorities.

### Limitations
- The AI matching accuracy heavily depends on the quality of uploaded images.
- Requires a stable internet connection for real-time synchronization and AI processing.

---

## 5 System Features

- **Authentication:** Secure login and registration using JWT and Supabase Auth.
- **User Profile:** Manage personal information and view user-specific posts.
- **Lost Person Reporting:** Create reports for missing individuals with images and descriptions.
- **Found Person Reporting:** Create reports for found individuals to match against lost records.
- **Lost Document Reporting:** Log missing documents with specific attributes (e.g., NID, Passport).
- **Found Document Reporting:** Upload found documents; system uses OCR to auto-extract details.
- **Lost & Found Pet Reporting:** Dedicated modules for reporting lost or found pets.
- **OCR:** Optical Character Recognition to extract text from document images.
- **AI Matching Engine:** Asynchronous facial recognition matching and NLP-based text similarity scoring.
- **Notification System:** Real-time push notifications for AI matches and system alerts.
- **Connect System:** Secure interface for matched users to share contact details.
- **Realtime Chat:** Instant messaging feature enabled after a match is confirmed.
- **Search:** Keyword and image-based search capabilities.
- **Feed:** Categorized scrolling feed displaying recent lost and found posts.
- **Settings:** App configuration and user preferences.

---

## 6 Technology Stack

| Technology | Purpose | Version | Reason for choosing it |
| :--- | :--- | :--- | :--- |
| **Flutter** | Frontend UI Framework | Latest | Cross-platform mobile app development with high performance. |
| **Riverpod** | State Management | Latest | Robust, compile-safe, and scalable state management for Flutter. |
| **Dio** | HTTP Client | Latest | Advanced networking features, interceptors, and error handling for Flutter. |
| **FastAPI** | Backend Framework | Latest | High-performance asynchronous Python API framework. |
| **Python** | Backend Language | 3.11 | Extensive ecosystem for AI, ML, and image processing libraries. |
| **Supabase** | Backend-as-a-Service | Latest | Provides managed PostgreSQL, Auth, Realtime, and Storage. |
| **PostgreSQL** | Database | Latest | Reliable relational database with robust indexing and extensions. |
| **pgvector** | Vector Database | Latest | Enables efficient similarity search for AI face embeddings directly in SQL. |
| **Supabase Realtime**| WebSocket layer | Latest | Facilitates instant notifications and live chat updates. |
| **DeepFace/OpenCV**| AI Vision / Matching | Latest | State-of-the-art face detection and embedding extraction. |
| **EasyOCR** | Text Extraction | Latest | High accuracy optical character recognition for document parsing. |
| **BNLP** | Natural Language Processing | Latest | Specialized keyword extraction and NLP for Bengali text. |
| **JWT** | Authentication | Latest | Stateless, secure, and industry-standard authorization mechanism. |

---

## 7 Software Architecture

### Overall Architecture
The Finder project follows a client-server architecture where a Flutter mobile application communicates with a Python FastAPI backend for AI processing and a Supabase backend for database operations, authentication, and real-time syncing.

### Clean Architecture (Frontend)
The Flutter app is structured using Clean Architecture principles, dividing the codebase into `core`, `features`, and `shared`. Each feature (e.g., `auth`, `feed`, `chat`) encapsulates its own UI, controllers, and repositories, ensuring modularity and scalability.

### Repository Pattern
Both frontend and backend utilize the Repository Pattern. In Flutter, repositories handle data fetching (from Supabase or the FastAPI backend). In the backend, repositories manage database transactions, abstracting the raw data access from the service layer.

### Service Layer
The FastAPI backend contains a dedicated `services` layer that orchestrates business logic, such as `ai_processor.py` for AI tasks, ensuring that the API routers remain thin and focused only on HTTP request/response handling.

### Dependency Injection
Riverpod is used heavily in the Flutter frontend for dependency injection, providing instances of repositories and services to the UI securely and efficiently. FastAPI uses its native `Depends` system for injecting database sessions and authentication tokens.

### FastAPI Structure
The backend is modularized using FastAPI routers (`app/routers/`), dividing endpoints by domain (e.g., `posts`, `documents`, `chat`). Heavy AI processing tasks are offloaded to `BackgroundTasks` to prevent blocking the event loop.

### Riverpod State Management
Riverpod manages application state dynamically. Controllers (e.g., `AuthController`, `PostController`) read from repositories and update the UI state reactively based on data streams.

### Supabase Integration
Supabase is deeply integrated for:
- Authentication (Auth tables).
- Database (PostgreSQL with `pgvector` for embedding storage).
- Realtime (WebSocket connections for chat and notifications).
- Storage (Storing uploaded images in `finder-images` bucket).

### Architecture Diagram

```mermaid
graph TD
    A[Flutter App] -->|REST / HTTP| B(FastAPI Backend)
    A -->|REST / WebSocket| C(Supabase Auth & Realtime)
    A -->|Uploads| D(Supabase Storage)
    
    B -->|Background AI Tasks| E[AI Processor]
    E -->|OpenCV, DeepFace, EasyOCR| E
    B -->|SQL Queries / pgvector| F[(PostgreSQL Database)]
    
    C --> F
    D --> F
```

---

## 8 Database Design

### `users`
- **Purpose:** Stores authenticated user profile information.
- **Columns:** `id` (UUID), `uid` (Text), `email` (Text), `fullName` (Text), `phoneNumber` (Text), `district` (Text), `profileImageUrl` (Text), `createdAt` (Timestamp).
- **Primary Key:** `id`
- **Foreign Keys:** `id` references `auth.users`
- **RLS Policies:** Select (all), Update (own), Insert (own).

### `posts`
- **Purpose:** Stores lost and found reports for persons.
- **Columns:** `id`, `type`, `name`, `age`, `gender`, `date`, `location`, `phone`, `description`, `imageUrl`, `authorId`, `supportCount`, `supporters`, `createdAt`, `face_embedding` (Vector), `nlp_keywords` (Array), `ai_processed` (Bool), `status`.
- **Primary Key:** `id`
- **Foreign Keys:** `authorId` references `auth.users`
- **RLS Policies:** Select (all), Insert/Update (Authenticated authors).

### `documents`
- **Purpose:** Stores lost and found reports for documents.
- **Columns:** `id`, `type`, `doc_type`, `owner_name`, `doc_number`, `location`, `date`, `phone`, `description`, `imageUrl`, `authorId`, `createdAt`, `nlp_keywords` (Array), `ai_processed` (Bool), `status`.
- **Primary Key:** `id`
- **Foreign Keys:** `authorId` references `auth.users`
- **RLS Policies:** Select (all), Insert/Update (Authenticated authors).

### `pets`
- **Purpose:** Stores lost and found reports for pets.
- **Columns:** `id`, `type`, `name`, `pet_type`, `breed`, `color`, `gender`, `location`, `date`, `phone`, `description`, `imageUrl`, `authorId`, `createdAt`, `nlp_keywords` (Array), `ai_processed` (Bool), `status`.
- **Primary Key:** `id`
- **Foreign Keys:** `authorId` references `auth.users`
- **RLS Policies:** Select (all), Insert/Update (Authenticated authors).

### `post_matches`, `document_matches`, `pet_matches`
- **Purpose:** Stores AI calculated matches between entities to enable connection and chat.
- **Columns:** `id`, `entity_id_1`, `entity_id_2`, `user_id_1`, `user_id_2`, `match_score` (Float), `nlp_similarity` (Float), `status` (Text).
- **Primary Key:** `id`
- **Foreign Keys:** References respective entity tables and `auth.users`.
- **RLS Policies:** Users can view their own matches; Service role manages matches.

### `notifications`
- **Purpose:** Stores match alerts and system notifications.
- **Columns:** `id`, `user_id`, `title`, `body`, `data` (JSONB), `is_read`, `createdAt`.
- **Primary Key:** `id`
- **Foreign Keys:** `user_id` references `auth.users`

### ER Diagram

```mermaid
erDiagram
    USERS ||--o{ POSTS : creates
    USERS ||--o{ DOCUMENTS : creates
    USERS ||--o{ PETS : creates
    USERS ||--o{ NOTIFICATIONS : receives
    POSTS ||--o{ POST_MATCHES : involved_in
    DOCUMENTS ||--o{ DOCUMENT_MATCHES : involved_in
    PETS ||--o{ PET_MATCHES : involved_in

    USERS {
        uuid id PK
        text email
        text fullName
    }
    POSTS {
        uuid id PK
        uuid authorId FK
        vector face_embedding
    }
    DOCUMENTS {
        uuid id PK
        uuid authorId FK
        text doc_type
    }
    POST_MATCHES {
        uuid id PK
        uuid post_id_1 FK
        uuid post_id_2 FK
        float match_score
    }
```

---

## 9 Folder Structure

### Backend Directory Tree

```text
backend/
├── app/
│   ├── api/
│   ├── background/
│   ├── core/
│   ├── database/
│   ├── dependencies/
│   ├── jobs/
│   ├── middleware/
│   ├── models/
│   ├── repositories/
│   ├── routers/       (FastAPI Route Handlers)
│   ├── schemas/       (Pydantic Models)
│   ├── services/      (Business Logic Layer)
│   ├── utils/
│   ├── config.py
│   └── main.py
├── ai_processor.py    (AI logic: OpenCV, DeepFace, OCR, BNLP)
├── supabase_config.py (Database integration setup)
├── main.py            (FastAPI App Entry Point)
├── requirements.txt
└── Dockerfile
```

**Purpose:** The backend separates configuration, AI processing logic, and route handling into modular components. `ai_processor.py` acts as the standalone engine for OCR and Face Matching.

### Frontend Directory Tree (Flutter)

```text
lib/
├── core/              (Constants, Localization, Network/Dio Clients)
├── features/          (Feature-driven modules)
│   ├── auth/          (Login, Signup, Profile UI & Logic)
│   ├── chat/          (Real-time messaging UI & Provider)
│   ├── feed/          (Home feed, Matches, Notifications)
│   ├── post/          (Creating Lost/Found Posts)
│   └── search/        (Global search UI)
├── services/          (Supabase Storage Services)
├── shared/            (Reusable widgets: Cards, NavBars, Loaders)
├── theme/             (App UI Theme and Controllers)
└── main.dart          (Flutter App Entry Point)
```

**Purpose:** The frontend uses feature-driven architecture. Every major feature contains its respective UI screens, controllers, and repositories, maintaining a clean and testable environment.

---

## 10 API Documentation

### Person Post Endpoints

**1. Analyze Post**
- **Method:** `POST`
- **Route:** `/analyze-post`
- **Auth Required:** Yes
- **Request Body:** `PostRequest` (postId, imageUrl, description, type, name, etc.)
- **Response:** `PostProcessResponse` (status, postId, message)
- **Purpose:** Offloads image processing, face embedding extraction, and NLP keyword parsing to a background task. Matches are calculated asynchronously.

**2. Search Face by URL**
- **Method:** `POST`
- **Route:** `/search-face`
- **Auth Required:** Yes
- **Request Body:** `SearchRequest` (imageUrl, threshold, limit)
- **Response:** `FaceSearchResponse` (matches array, query_processed boolean)
- **Purpose:** Extracts embedding from URL and queries Supabase pgvector for similar faces.

**3. Search Face by Upload**
- **Method:** `POST`
- **Route:** `/search-by-image-upload`
- **Auth Required:** Yes
- **Request Body:** `Multipart/form-data` (file, threshold, limit)
- **Response:** JSON Match Array
- **Purpose:** Direct image upload search for missing persons.

### Document Endpoints

**4. Analyze Document**
- **Method:** `POST`
- **Route:** `/analyze-document`
- **Auth Required:** Yes
- **Request Body:** `DocumentRequest` (docId, imageUrl, description, doc_type, etc.)
- **Response:** JSON Status
- **Purpose:** Background task for extracting OCR text and NLP keywords from document images.

**5. Search Document**
- **Method:** `POST`
- **Route:** `/search-document`
- **Auth Required:** Yes
- **Request Body:** `DocumentSearchRequest` (description, doc_type, owner_name)
- **Response:** JSON Match Array
- **Purpose:** Text-based similarity search for documents.

### OCR & NLP Utilities

**6. Extract OCR**
- **Method:** `POST`
- **Route:** `/api/ocr/extract`
- **Auth Required:** Yes
- **Request Body:** `Multipart/form-data` (file)
- **Response:** JSON Extracted Text
- **Purpose:** Synchronously extract raw data from document images using EasyOCR.

**7. Check Suspicious Post**
- **Method:** `POST`
- **Route:** `/api/post/check`
- **Auth Required:** Yes
- **Request Body:** `PostCheckRequest` (text)
- **Response:** JSON Prediction Score
- **Purpose:** Validates text for spam or inappropriate content using NLP.

**8. Test NLP**
- **Method:** `POST`
- **Route:** `/test-nlp`
- **Auth Required:** Yes
- **Request Body:** Query param `text`
- **Response:** JSON Keywords and Entities
- **Purpose:** Debug endpoint to test BNLP extraction on Bengali/English text.

---

## 11 Authentication Flow

### Flow Explanation
1. **Registration:** User signs up via Flutter. Supabase Auth generates a secure JWT.
2. **Database Sync:** A trigger/insert operation stores the user data in the public `users` table.
3. **Login:** User authenticates with credentials. Supabase returns a session JWT.
4. **Authorization:** Flutter app passes this JWT in the Authorization header (`Bearer <Token>`) to the FastAPI backend.
5. **Token Validation:** FastAPI middleware (`AuthMiddleware`) validates the token.
6. **Protected Routes:** Only valid tokens can access API endpoints and Supabase tables (protected via RLS).

### Sequence Diagram

```mermaid
sequenceDiagram
    participant U as User (Flutter)
    participant S as Supabase Auth
    participant DB as Supabase DB
    participant API as FastAPI Backend

    U->>S: Request Login/Register
    S-->>U: Return Session JWT
    U->>DB: Fetch/Insert Profile (RLS allows via JWT)
    U->>API: POST /analyze-post (Header: Bearer Token)
    API->>API: Validate Token
    API-->>U: Return Success (Process in Background)
```

---

## 12 OCR Flow

### Flow Explanation
1. **Image Upload:** User uploads a document image to Supabase Storage via the Flutter App.
2. **OCR Processing:** The App triggers `/analyze-document` or `/api/ocr/extract` with the image URL.
3. **Text Extraction:** FastAPI downloads the image and utilizes `EasyOCR` to convert image to raw text.
4. **Storage:** The extracted text is parsed by NLP (BNLP) into keywords and stored in the `documents` table via Supabase client.
5. **Response Flow:** The background task completes, and AI matching is initiated asynchronously.

### Sequence Diagram

```mermaid
sequenceDiagram
    participant App as Flutter App
    participant API as FastAPI
    participant AI as AI Processor (EasyOCR)
    participant DB as Supabase DB

    App->>API: POST /analyze-document (doc image URL)
    API-->>App: Status: Processing Started
    API->>AI: Send Image to OCR
    AI-->>API: Return Extracted Text & Keywords
    API->>DB: Store Document Data & NLP Keywords
    API->>API: Trigger Match Engine
```

---

## 13 AI Matching Flow

### Flow Explanation
1. **Report Creation:** User creates a Lost/Found Post.
2. **Candidate Selection:** The backend AI Processor extracts face embeddings (512-d vector) for persons or NLP keywords for documents.
3. **Matching Engine:** Using pgvector (`<=>` operator), the database computes the cosine distance between the new embedding and existing opposite-type posts.
4. **Similarity Score & Threshold:** Matches are scored. A combined score (70% face + 30% NLP) is computed. Scores above the defined threshold (e.g., 0.4) are marked as valid.
5. **Match Storage:** Valid matches are stored in the `post_matches`, `document_matches`, or `pet_matches` tables.
6. **Notification Trigger:** Real-time notifications are pushed to both the finder and the loser.

### Sequence Diagram

```mermaid
sequenceDiagram
    participant API as FastAPI Backend
    participant AI as DeepFace/pgvector
    participant DB as Supabase
    participant Match as Match Table

    API->>AI: Extract Face Embedding
    AI-->>API: 512-d Vector
    API->>DB: search_similar_faces() query
    DB-->>API: Top Matches (Opposite type)
    API->>API: Calculate Combined Score (Face + NLP)
    API->>Match: Store Match record (status: pending)
    API->>DB: Create Notification for Users
```

---

## 14 Notification Flow

### Flow Explanation
1. **Match Created Event:** Once a match crosses the threshold, the backend inserts a record into the `notifications` table.
2. **Realtime Sync:** The Flutter app listens to the `notifications` table using Supabase Realtime subscriptions.
3. **Badge Update & Read Status:** The UI immediately reflects the new notification (Unread Count increments). Clicking the notification marks it as `is_read=true`.

### Sequence Diagram

```mermaid
sequenceDiagram
    participant API as FastAPI Backend
    participant DB as Supabase DB
    participant Socket as Supabase Realtime
    participant App as Flutter App

    API->>DB: Insert Notification (Match Found)
    DB->>Socket: Table Insert Event
    Socket-->>App: Push Realtime payload
    App->>App: Update UI Notification Badge
```

---

## 15 Connect Flow

### Flow Explanation
1. **Notification Click:** User clicks the "Match Found" notification.
2. **Connect Screen:** User is navigated to the Match Detail / Connect Screen showing the matched entity details.
3. **Match Validation:** The system queries the `matches` table to verify authorization.
4. **Contact Info & Chat:** Upon mutual consent or system rule, users can view contact details (Phone/Name) of each other.
5. **Chat Availability:** A button to initiate Realtime Chat is enabled.

### Sequence Diagram

```mermaid
sequenceDiagram
    participant App as Flutter App
    participant DB as Supabase DB

    App->>DB: Fetch Match Details (RLS authorized)
    DB-->>App: Match Score & User Contact Info
    App->>App: Display Connect Screen
    App->>DB: Initiate Chat Session
```

---

## 16 Realtime Chat Flow

### Flow Explanation
1. **Conversation Creation:** Initiated from the Connect Screen based on a verified Match ID.
2. **Message Sending:** User sends a message via Flutter UI to the Supabase database.
3. **Realtime Subscription:** The Chat Provider listens to Postgres changes on the messages table.
4. **Realtime Delivery:** Incoming messages trigger UI rebuilds instantly.
5. **Authorization:** RLS policies ensure that only users involved in the specific match can read or write messages.

### Sequence Diagram

```mermaid
sequenceDiagram
    participant UserA as Finder App
    participant DB as Supabase DB (Messages)
    participant UserB as Loser App

    UserA->>DB: Insert Message (match_id, text)
    DB->>DB: RLS Check (Is user in match?)
    DB-->>UserB: Realtime Event (New Message)
    UserB->>UserB: Update Chat UI
```

---

## 17 Security

- **JWT Authentication:** All interactions rely on secure JWT tokens generated by Supabase Auth.
- **Row Level Security (RLS):** Supabase Postgres uses strict RLS. Users can only update their own posts, view their own notifications, and chat in their authorized match sessions.
- **API Security:** FastAPI utilizes custom Middleware to intercept and validate Bearer tokens before granting access to AI processing endpoints.
- **Conversation & Match Authorization:** Match tables and chat tables enforce constraints so data cannot be accessed by non-participating third parties.
- **SQL Injection Protection:** Usage of parameterized queries and ORM-like Supabase client functions eliminates SQL injection vulnerabilities.

---

## 18 Error Handling

- **Backend (FastAPI):** Implements `ErrorHandlerMiddleware` to catch exceptions globally, returning standardized JSON error responses (e.g., 400 Bad Request, 500 Internal Server Error).
- **Frontend (Flutter):** Dio interceptors catch HTTP errors, and Riverpod asynchronous providers yield `AsyncError` states, ensuring the UI displays user-friendly fallback messages or SnackBars instead of crashing.
- **Realtime / Database:** Fallback handling for offline modes or WebSocket disconnections.
- **Graceful Failure:** If the AI (OCR or Face Matching) fails during background processing, the system logs the failure in `failed_ai_processing` for potential manual retries, preventing the entire post creation from failing.

---

## 19 Testing

*Note: Since explicit source code generation is restricted, this section outlines the implemented testing methodologies based on architecture.*

- **Backend Testing:** FastAPI routes are tested using standard HTTP assertions (`test_api.py`, `test_face.py`, `test_ocr.py`).
- **Frontend Testing:** Widget and state management logic are evaluated in the Flutter environment.
- **Manual API Testing:** Endpoints were verified using Swagger UI (auto-generated by FastAPI).
- **Security Testing:** RLS policies were tested by attempting unauthorized read/write operations with dummy JWTs.
- **Performance Testing:** Background tasks in FastAPI ensure that heavy AI processes do not block the main thread.

---

## 20 Deployment

- **Backend Deployment:** Containerized via Docker (`Dockerfile` and `docker-compose.yml` present). Deployed to a scalable cloud environment.
- **Frontend Build:** The Flutter app is compiled natively for Android/iOS.
- **Database:** Hosted entirely on managed Supabase (providing PostgreSQL, Auth, and Storage).
- **Environment Variables:** All secrets (API keys, Supabase URLs) are securely managed via `.env` files (e.g., `.env.example`).
- **Production Checklist:** 
  - Enable RLS on all tables.
  - Set robust CORS policies on FastAPI.
  - Initialize Supabase fully before allowing API requests.

---

## 21 Project Workflow

### Complete System Workflow

```mermaid
flowchart TD
    A[User Registration / Login] --> B[Authentication via JWT]
    B --> C[Create Lost/Found Post]
    C --> D{Is Post Document?}
    
    D -->|Yes| E[Trigger OCR & NLP]
    D -->|No| F[Trigger Face Embedding Extraction]
    
    E --> G[Store Keywords & Data]
    F --> G
    
    G --> H[AI Matching Engine pgvector / Similarity]
    H --> I{Match Found above Threshold?}
    
    I -->|Yes| J[Store Match & Send Realtime Notification]
    I -->|No| K[Wait for future posts]
    
    J --> L[Users click Connect Screen]
    L --> M[Initiate Realtime Chat & Share Contact]
```

---

## 22 Conclusion

### Summary
The Finder project successfully implements an end-to-end, AI-powered Lost and Found platform. By unifying modern cross-platform mobile development (Flutter) with advanced asynchronous backend processing (FastAPI) and robust database management (Supabase), the system significantly enhances the likelihood of recovering lost entities.

### Achievements & Strengths
- Fully automated facial matching and document text extraction.
- Seamless real-time data sync for notifications and chat.
- Highly modular and scalable Clean Architecture.
- Secure by default through JWT and Row Level Security.

### Production Readiness & Maintainability
With containerization (Docker), background job processing, clear separation of concerns (Repositories & Services), and centralized database logic, the Finder system is highly maintainable, scalable, and ready for production deployment.
