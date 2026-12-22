# Postman presentation guide

This guide assumes the API is running locally on `http://127.0.0.1:3000`.

## 1. Start the API first

Open PowerShell in the project directory, activate the virtual environment, and start the server:

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 3000
```

Do not close that terminal. It is the server process.

Check that the API is alive in a browser:

```text
http://127.0.0.1:3000/v1/health
```

Expected response:

```json
{
  "status": "ok",
  "database": "connected"
}
```

## 2. Import the Postman files

1. Open Postman.
2. Click **Import**.
3. Select `Kisii_Library_API.postman_collection.json`.
4. Click **Import** again and select `Kisii_Library_Local.postman_environment.json`.
5. In the top-right environment selector, choose **Kisii Library Local Environment**.
6. Open the environment editor and set `loginEmail` and `loginPassword` to the values you placed in your local `.env` file for the librarian account.
7. Save the environment.

The collection is grouped into System, Auth, Books, Members, Loans, Reservations, Fines & Payments, Catalog, Notifications, External, and AI.

## 3. First request: health check

Open **System → GET /health (checkHealth)** and click **Send**.

Expected status: `200 OK`. The response must show `status` as `ok` and `database` as `connected`.

## 4. Log in as librarian

Open **Auth → POST /auth/login (login)**. The body is already configured with environment variables:

```json
{
  "email": "{{loginEmail}}",
  "password": "{{loginPassword}}"
}
```

Click **Send**. A successful response includes `token`, `memberId`, and `role: librarian`. The request's test script automatically stores the token in the `token` environment variable. Protected requests use `Authorization: Bearer {{token}}`.

If login returns `401`, check the credentials in `.env` and run `python -m app.seed` again.

## 5. Create sample catalogue data

While logged in as librarian, send these requests in order:

1. **Catalog → POST /categories**. The test script saves the new `categoryId`.
2. **Catalog → POST /authors**. The test script saves the new `authorId`.
3. **Books → POST /books**. It uses `categoryId` and `authorId` from the environment and saves the returned `bookId`.
4. **Books → GET /books** to confirm the catalogue record is listed.
5. **Books → GET /books/{{bookId}}** to retrieve the created record.

If you already created a category, author, or book, do not run a duplicate POST with the same unique name/ISBN. Use the GET requests instead and update the corresponding environment variable with the returned ID.

## 6. Register a member and log in as that member

1. Send **Members → POST /members**. The example body uses `memberEmail` and `memberPassword`; the test script saves `memberId`.
2. Change `loginEmail` to the same `memberEmail` value.
3. Change `loginPassword` to the same `memberPassword` value.
4. Send **Auth → POST /auth/login** again. The saved token is now a member token.
5. Send **Members → GET /members/{{memberId}}** to view the profile.

A member token is intentionally restricted. It cannot create books, list all members, create categories, or perform librarian-only actions. To switch back to librarian operations, restore the librarian values in `loginEmail` and `loginPassword`, then send the login request again.

## 7. Borrow and return a book

With the member token selected:

1. Send **Loans → POST /loans**. The request uses the saved `bookId` and `memberId`, and saves `loanId`.
2. Send **Loans → GET /loans/{{loanId}}**.
3. Send **Loans → POST /loans/{{loanId}}/renew** to demonstrate renewal, or **POST /loans/{{loanId}}/return** to return the book.
4. Log in as librarian and send **Books → GET /books/{{bookId}}**. Confirm `availableCopies` has increased after return.

The default initial loan period is 14 days. The default renewal limit is two. These are configurable demonstration defaults, not a claim about official university policy.

## 8. Reservations, fines and payments

With a member token, use **Reservations → POST /reservations** and then the GET/DELETE reservation requests. A book reservation is marked `ready` when copies are available or `waiting` when none are available.

A fine is created when a book is returned late, or when **Fines & Payments → POST /fines/calculate** is called for an overdue loan. Use **GET /fines** to find the generated fine, then copy its `id` into the environment variable `fineId` before calling **GET /fines/{{fineId}}**, **POST /payments/mpesa/initiate**, or **POST /fines/{{fineId}}/pay**.

For a new loan, the due date is in the future, so fine calculation normally returns `amount: 0`. To demonstrate an overdue fine immediately, use a local test database and change the chosen loan's `due_date` to a date in the past before calling the calculate endpoint. Do not alter a real library database for a class demo.

**M-Pesa note:** the local API uses a mock adapter. It returns a `LOCAL-...` checkout reference only. No STK push, phone prompt, or real payment is performed. A real Daraja connection requires institutional credentials and a verified payment callback.

## 9. Notifications and external/AI endpoints

- `POST /notifications`, `/notifications/email`, and `/notifications/sms` create pending queue records. They do not send real email or SMS until a delivery provider/worker is connected.
- `GET /external/isbn/{isbn}` uses Open Library by default. It needs internet access. If the ISBN is not found, the API returns a not-found error.
- `GET /external/students/verify?regNo=...` checks the local synthetic member list unless `STUDENT_REGISTRY_URL` is configured. This is not the real Kisii University student registry.
- The AI endpoints demonstrate catalogue recommendations, keyword search, demand estimation, category suggestions, and catalogue Q&A using local data. They are a baseline implementation, not an external trained model.

## 10. How to show the lecturer the generated API documentation

While the server is running, open:

- Swagger UI: `http://127.0.0.1:3000/docs`
- OpenAPI JSON: `http://127.0.0.1:3000/openapi.json`

The generated OpenAPI document has 32 paths and 44 operation IDs. The lecturer's original contract should remain the source of truth for request/response compatibility.

## Recommended short presentation sequence

1. Health check.
2. Librarian login and automatic bearer-token storage.
3. Create category, author, and book.
4. Register a student and log in as that student.
5. Borrow a book and show available-copy count changing.
6. Create a reservation.
7. Show fine calculation and the M-Pesa mock response.
8. Show queued notification and one AI-assisted catalogue endpoint.
9. Finish on `/docs` to show the API operation groups.
