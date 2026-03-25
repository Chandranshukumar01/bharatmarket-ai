# Module Interfaces

To prevent the monolithic "9000+ line codebase loop", the application boundaries are defined below.

## 1. `backend/api/` (Route layer)
- **Role**: Receives HTTP requests, validates inputs via Pydantic (`backend/models/`), parses auth tokens, and calls `services/`.
- **Contract IN**: HTTP Requests + Headers.
- **Contract OUT**: JSON Responses or HTTP Error Codes.
- **Rule**: NO business logic or direct DB calls here. Only delegation.

## 2. `backend/services/` (Business logic)
- **Role**: Enacts application rules. E.g., `campaign_generation`, `ab_testing`.
- **Contract IN**: Validated Python primitive data or Pydantic models.
- **Contract OUT**: Processed data models or boolean success values.
- **Dependencies**: May call `backend/db/` for persistence or `backend/utils/` for infra logic.

## 3. `backend/models/` (Data schemas)
- **Role**: Defines data shape (SQLAlchemy for DB, Pydantic for API).
- **Contract**: Strictly static type definitions. No functional methods other than property formats.

## 4. `backend/db/` (Persistence)
- **Role**: Handles specific SQLAlchemy session context and raw SQL execution.

## 5. `backend/utils/` (Helpers)
- **Role**: Reusable, pure functional code (caching wrappers, circuit breakers, singleflight).
- **Rule**: Must not depend on `services/` or `api/`.
