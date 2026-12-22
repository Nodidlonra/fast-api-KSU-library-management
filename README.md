# Kisii University Library Management API (FastAPI)

This repository contains the FastAPI implementation for the Kisii University Library Management System, built against the lecturer's canonical OpenAPI contract. The contract defines **32 paths and 44 operations**.

## Repository contents

- **`Kisii-Library-Management-API-Source.zip`**: complete runnable source project, tests, configuration template, generated implementation OpenAPI file, documentation, and Postman assets.
- **`Postman/Kisii_Library_API.postman_collection.json`**: all 44 API requests, grouped by feature.
- **`Postman/Kisii_Library_Local.postman_environment.json`**: local Postman variables.
- **`Postman/POSTMAN_PRESENTATION_GUIDE.md`**: guided Postman demo.
- **`docs/lecturer-compliance-matrix.md`**: operation and implementation notes (also included in the source archive).

## 1. Download and extract the source

Download `Kisii-Library-Management-API-Source.zip` from this repository and extract it. Open PowerShell in the extracted `kisii-library-management-api` folder. The project root is the folder containing `requirements.txt`, `app/`, and `tests/`.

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

## 5. Open the project in Postman

1. Open Postman.
2. Select **Import**.
3. Import both JSON files in the repository's `Postman` folder: the collection and the local environment.
4. Select **Kisii Library Local Environment** in the environment selector.
5. Edit the `loginEmail` and `loginPassword` environment values to match the librarian configured in `.env`.
6. Ensure the server is running, then send **Auth → Login**.
7. The login request stores the returned bearer token in the `token` variable. Protected requests use it automatically.
8. Run the requests in feature folders. For dependent operations, use the IDs returned by earlier requests or update the relevant environment variables.

The collection's `baseUrl` variable should be `http://127.0.0.1:3000/v1`. The default collection values are placeholders, not real credentials.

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
- Student-registry verification supports a local synthetic/demo mode or a configured registry service.
- M-Pesa is in mock mode by default. Live payments require valid Daraja credentials and a production-grade callback/verification setup.
- Email and SMS operations queue notifications. Actual delivery needs provider credentials and delivery workers.
- AI routes use local catalogue-based behavior by default. Live model integration requires configured credentials and appropriate review.

## Contract and scope

The implementation was prepared against the canonical `library-openapi-spec.yaml` in the team's original `Nodidlonra/library-management-system` repository. That repository has not been modified as part of this new repository setup. This FastAPI repository is a separate implementation.

The contract is the source of truth for HTTP paths, methods, operation names, request/response schemas, and security requirements. Any change to the API contract should be coordinated with the lecturer/team and reflected in the tests and Postman collection.
