"""Build the Postman v2.1 collection and local environment from the API routes."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

requests = [
    ("System", "checkHealth", "GET", "/health", False, None, None),
    ("Auth", "login", "POST", "/auth/login", False, {"email": "{{loginEmail}}", "password": "{{loginPassword}}"}, None),
    ("Books", "listBooks", "GET", "/books?q={{searchTerm}}&page=1&limit=20", True, None, None),
    ("Books", "createBook", "POST", "/books", True, {"isbn": "9780000000001", "title": "Introduction to Computer Science", "description": "A foundational computing text", "publisher": "Kisii University Press", "publishedYear": 2024, "categoryId": "{{categoryId}}", "authorIds": ["{{authorId}}"], "totalCopies": 3}, "bookId"),
    ("Books", "getBook", "GET", "/books/{{bookId}}", True, None, None),
    ("Books", "replaceBook", "PUT", "/books/{{bookId}}", True, {"isbn": "9780000000001", "title": "Introduction to Computer Science", "description": "Updated description", "publisher": "Kisii University Press", "publishedYear": 2024, "categoryId": "{{categoryId}}", "authorIds": ["{{authorId}}"], "totalCopies": 3}, None),
    ("Books", "updateBook", "PATCH", "/books/{{bookId}}", True, {"description": "Updated book description"}, None),
    ("Books", "deleteBook", "DELETE", "/books/{{bookId}}", True, None, None),
    ("Members", "listMembers", "GET", "/members?page=1&limit=20", True, None, None),
    ("Members", "registerMember", "POST", "/members", False, {"regNo": "CS/0001/2026", "fullName": "Postman Demo Student", "email": "{{memberEmail}}", "phone": "0700000000", "memberType": "student", "password": "{{memberPassword}}"}, "memberId"),
    ("Members", "getMember", "GET", "/members/{{memberId}}", True, None, None),
    ("Members", "updateMember", "PATCH", "/members/{{memberId}}", True, {"phone": "0712345678"}, None),
    ("Members", "deactivateMember", "POST", "/members/{{memberId}}/deactivate", True, None, None),
    ("Loans", "listLoans", "GET", "/loans?page=1&limit=20", True, None, None),
    ("Loans", "borrowBook", "POST", "/loans", True, {"bookId": "{{bookId}}", "memberId": "{{memberId}}"}, "loanId"),
    ("Loans", "getLoan", "GET", "/loans/{{loanId}}", True, None, None),
    ("Loans", "returnLoan", "POST", "/loans/{{loanId}}/return", True, None, None),
    ("Loans", "renewLoan", "POST", "/loans/{{loanId}}/renew", True, None, None),
    ("Reservations", "listReservations", "GET", "/reservations?page=1&limit=20", True, None, None),
    ("Reservations", "createReservation", "POST", "/reservations", True, {"bookId": "{{bookId}}", "memberId": "{{memberId}}"}, "reservationId"),
    ("Reservations", "getReservation", "GET", "/reservations/{{reservationId}}", True, None, None),
    ("Reservations", "cancelReservation", "DELETE", "/reservations/{{reservationId}}", True, None, None),
    ("Fines & Payments", "listFines", "GET", "/fines?page=1&limit=20", True, None, None),
    ("Fines & Payments", "getFine", "GET", "/fines/{{fineId}}", True, None, None),
    ("Fines & Payments", "calculateFine", "POST", "/fines/calculate", True, {"loanId": "{{loanId}}"}, None),
    ("Fines & Payments", "payFine", "POST", "/fines/{{fineId}}/pay", True, {"mpesaReceipt": "QJK1ABC234"}, None),
    ("Catalog", "listCategories", "GET", "/categories", False, None, None),
    ("Catalog", "createCategory", "POST", "/categories", True, {"name": "Postman Demo - Computer Science", "description": "Programming and computing"}, "categoryId"),
    ("Catalog", "getCategory", "GET", "/categories/{{categoryId}}", False, None, None),
    ("Catalog", "listAuthors", "GET", "/authors?page=1&limit=20", False, None, None),
    ("Catalog", "createAuthor", "POST", "/authors", True, {"name": "Grace Hopper", "bio": "Computer scientist and programming-language pioneer"}, "authorId"),
    ("Catalog", "getAuthor", "GET", "/authors/{{authorId}}", False, None, None),
    ("Notifications", "listNotifications", "GET", "/notifications?page=1&limit=20", True, None, None),
    ("Notifications", "sendNotification", "POST", "/notifications", True, {"memberId": "{{memberId}}", "channel": "email", "subject": "Library notice", "message": "Your requested book is ready."}, None),
    ("External", "lookupBookByIsbn", "GET", "/external/isbn/{{isbn}}", True, None, None),
    ("External", "verifyStudentEnrollment", "GET", "/external/students/verify?regNo=CS%2F0001%2F2026", False, None, None),
    ("External", "initiateMpesaPayment", "POST", "/payments/mpesa/initiate", True, {"fineId": "{{fineId}}", "phone": "254700000000"}, None),
    ("AI", "getBookRecommendations", "GET", "/ai/recommendations/{{memberId}}", True, None, None),
    ("AI", "searchBooks", "GET", "/ai/search?q={{searchTerm}}", True, None, None),
    ("Notifications", "sendEmailNotification", "POST", "/notifications/email", True, {"memberId": "{{memberId}}", "subject": "Library account update", "message": "This is a queued email notification."}, None),
    ("Notifications", "sendSmsNotification", "POST", "/notifications/sms", True, {"memberId": "{{memberId}}", "message": "This is a queued SMS notification."}, None),
    ("AI", "forecastBookDemand", "GET", "/ai/forecast/demand?categoryId={{categoryId}}&horizonDays=30", True, None, None),
    ("AI", "suggestBookCategories", "POST", "/ai/categorize", True, {"title": "Python programming for computer science students", "description": "An introduction to programming, algorithms and software development", "authorNames": ["Grace Hopper"]}, None),
    ("AI", "chatWithLibraryAssistant", "POST", "/ai/chat", True, {"message": "Find beginner books about Python programming", "conversationId": "postman-demo"}, None),
]


def make_item(operation_id, method, path, secured, body, save_var):
    headers = [{"key": "Accept", "value": "application/json"}]
    if secured:
        headers.append({"key": "Authorization", "value": "Bearer {{token}}", "type": "text"})
    request = {
        "method": method,
        "header": headers,
        "url": "{{baseUrl}}" + path,
    }
    if body is not None:
        request["header"].append({"key": "Content-Type", "value": "application/json"})
        raw_body = json.dumps(body, indent=2)
        for numeric_var in ["categoryId", "authorId", "bookId", "memberId", "loanId", "fineId"]:
            raw_body = raw_body.replace('"{{' + numeric_var + '}}"', "{{" + numeric_var + "}}")
        request["body"] = {"mode": "raw", "raw": raw_body, "options": {"raw": {"language": "json"}}}
    tests = []
    if operation_id == "login":
        tests = [
            {"listen": "test", "script": {"type": "text/javascript", "exec": [
                "pm.test('Login returns HTTP 200', () => pm.response.to.have.status(200));",
                "const data = pm.response.json();",
                "pm.environment.set('token', data.token);",
                "pm.environment.set('authenticatedRole', data.role);",
                "pm.environment.set('authenticatedMemberId', data.memberId);",
                "if (data.role === 'librarian') pm.environment.set('librarianMemberId', data.memberId);",
                "if (data.role === 'member') pm.environment.set('memberId', data.memberId);",
            ]}}
        ]
    elif save_var:
        tests = [{"listen": "test", "script": {"type": "text/javascript", "exec": [
            f"pm.test('{operation_id} returns a created resource', () => pm.expect(pm.response.code).to.be.oneOf([200, 201]));",
            f"pm.environment.set('{save_var}', pm.response.json().id);",
        ]}}]
    return {"name": f"{method} {path} ({operation_id})", "request": request, "event": tests}

folders = {}
for record in requests:
    folder, op, method, path, secured, body, save_var = record
    folders.setdefault(folder, []).append(make_item(*record[1:]))

collection = {
    "info": {
        "_postman_id": "0e7d9e4d-3318-4a76-a7dd-2a0fd386f2c9",
        "name": "Kisii University Library API",
        "description": "Contract-first collection for the 44 operations in the Kisii University Library API. Set up the local environment, seed a librarian, log in, and then use the saved bearer token.",
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    },
    "item": [{"name": name, "item": items} for name, items in folders.items()],
    "variable": [
        {"key": "baseUrl", "value": "http://localhost:3000/v1"},
        {"key": "token", "value": ""},
        {"key": "loginEmail", "value": "librarian@example.com"},
        {"key": "loginPassword", "value": "replace-with-a-long-private-password"},
        {"key": "memberEmail", "value": "student@example.com"},
        {"key": "memberPassword", "value": "StudentPass123!"},
        {"key": "memberId", "value": "1"},
        {"key": "librarianMemberId", "value": "1"},
        {"key": "bookId", "value": "1"},
        {"key": "categoryId", "value": "1"},
        {"key": "authorId", "value": "1"},
        {"key": "loanId", "value": "1"},
        {"key": "fineId", "value": "1"},
        {"key": "reservationId", "value": "1"},
        {"key": "isbn", "value": "9780000000001"},
        {"key": "searchTerm", "value": "computer science"},
    ],
}

environment = {
    "id": "87a6d9d7-b305-48d5-bb55-a6fe0f341f10",
    "name": "Kisii Library Local Environment",
    "values": [
        {"key": "baseUrl", "value": "http://localhost:3000/v1", "enabled": True},
        {"key": "token", "value": "", "enabled": True},
        {"key": "loginEmail", "value": "librarian@example.com", "enabled": True},
        {"key": "loginPassword", "value": "replace-with-a-long-private-password", "enabled": True},
        {"key": "memberEmail", "value": "student@example.com", "enabled": True},
        {"key": "memberPassword", "value": "StudentPass123!", "enabled": True},
        {"key": "memberId", "value": "1", "enabled": True},
        {"key": "librarianMemberId", "value": "1", "enabled": True},
        {"key": "bookId", "value": "1", "enabled": True},
        {"key": "categoryId", "value": "1", "enabled": True},
        {"key": "authorId", "value": "1", "enabled": True},
        {"key": "loanId", "value": "1", "enabled": True},
        {"key": "fineId", "value": "1", "enabled": True},
        {"key": "reservationId", "value": "1", "enabled": True},
        {"key": "isbn", "value": "9780000000001", "enabled": True},
        {"key": "searchTerm", "value": "computer science", "enabled": True},
    ],
    "_postman_variable_scope": "environment",
    "_postman_exported_at": "2026-12-22T08:00:00.000Z",
    "_postman_exported_using": "ChatGPT",
}

postman = ROOT / "Postman"
postman.mkdir(exist_ok=True)
(postman / "Kisii_Library_API.postman_collection.json").write_text(json.dumps(collection, indent=2), encoding="utf-8")
(postman / "Kisii_Library_Local.postman_environment.json").write_text(json.dumps(environment, indent=2), encoding="utf-8")
print(f"Wrote {sum(len(v) for v in folders.values())} requests in {len(folders)} folders")
