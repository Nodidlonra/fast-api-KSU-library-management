# Kisii University Library Management API (FastAPI)

This repository contains the FastAPI implementation for the Kisii University Library Management System, built against the lecturer's canonical OpenAPI contract. The contract defines **32 paths and 44 operations**.

## Project source

Download **[Kisii-Library-Management-API-Source.zip](Kisii-Library-Management-API-Source.zip)**. The archive contains the complete runnable project:

- FastAPI application and SQLAlchemy database models
- Configuration template and requirements
- Tests and generated implementation OpenAPI document
- Lecturer compliance notes
- Postman collection with all 44 requests
- Postman local environment and presentation guide

## 1. Extract the source

Extract the ZIP. Open PowerShell in the extracted `kisii-library-management-api` folder. This is the project root containing `requirements.txt`, `app/`, `Postman/`, and `tests/`.

## 2. Install and configure

Create and activate a virtual environment:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Copy the configuration template:

```powershell
Copy-Item .env.example .env
```

Edit `.env`. Set a private librarian email and a password of at least 12 characters, and replace `JWT_SECRET` with a long random secret. Do not commit `.env`.

For local development the API uses SQLite. MySQL can be configured by changing `DATABASE_URL` to a SQLAlchemy PyMySQL connection string.

## 3. Create the database and librarian

Run:

```powershell
python -m app.seed
```

This creates the tables, sample categories, and librarian account using the values in `.env`.

## 4. Start the API

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 3000
```

Open:
- Swagger UI: http://127.0.0.1:3000/docs
- Health check: http://127.0.0.1:3000/v1/health

The API base URL is **http://127.0.0.1:3000/v1**.

## 5. Open the API in Postman

1. Open Postman and select **Import**.
2. From the extracted source project's `Postman` folder, import `Kisii_Library_API.postman_collection.json` and `Kisii_Library_Local.postman_environment.json`.
3. Select **Kisii Library Local Environment** in the environment selector.
4. Change `loginEmail` and `loginPassword` to match the librarian configured in `.env`.
5. Start the API, then send **Auth → Login**.
6. The login request stores the returned bearer token in the `token` variable. Protected requests use it automatically.
7. Run requests in the feature folders. For dependent operations, use IDs returned by earlier requests or update the relevant environment variables.

The collection's `baseUrl` should be `http://127.0.0.1:3000/v1`. Default credential values are placeholders, not real credentials. See `Postman/POSTMAN_PRESENTATION_GUIDE.md` for the recommended demonstration order.

## 6. Run automated tests

From the source project root:

```powershell
pytest
```

The current development test suite passes locally. Re-run it after making changes.

## Implementation notes

- Authentication uses signed bearer JWTs and password hashing.
- Member/librarian access rules and member ownership checks are enforced in the API.
- The database layer supports SQLite for local demonstration and MySQL via the connection string.
- Business defaults such as a 14-day loan period and KES 10 daily overdue fine are configurable demonstration values. Confirm the library's actual policy before production use.
- Student-registry verification supports local synthetic/demo mode or a configured registry service.
- M-Pesa is in mock mode by default. Live payments require valid Daraja credentials and a production-grade callback/verification setup.
- Email and SMS operations queue notifications. Actual delivery needs provider credentials and delivery workers.
- AI routes use local catalogue-based behavior by default. Live model integration requires configured credentials and appropriate review.

## Contract and scope

The implementation was prepared against the canonical `library-openapi-spec.yaml` in the team's original `Nodidlonra/library-management-system` repository. That original repository was not modified for this new repository. This FastAPI repository is a separate implementation.

The contract is the source of truth for HTTP paths, methods, operation names, request/response schemas, and security requirements. Coordinate any contract change with the lecturer/team and reflect it in the tests and Postman collection.
