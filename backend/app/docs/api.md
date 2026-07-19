# Finder REST API Documentation

This backend exposes API endpoints configured under prefix `/api/v1/`.

## Key Endpoints

- **Health**: `GET /api/v1/health/`
- **Auth**:
  - `POST /api/v1/auth/signup`
  - `POST /api/v1/auth/login`
  - `POST /api/v1/auth/logout`
- **Lost Reports**:
  - `POST /api/v1/lost/`
  - `GET /api/v1/lost/`
  - `GET /api/v1/lost/{report_id}`
- **Found Reports**:
  - `POST /api/v1/found/`
  - `GET /api/v1/found/`
- **Document Processing**:
  - `POST /api/v1/document/parse`
- **Match Alerts**:
  - `GET /api/v1/match/potential/{report_id}`
  - `POST /api/v1/match/confirm/{match_id}`
