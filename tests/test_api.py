from tests.conftest import create_librarian


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_health_and_public_reads(client):
    assert client.get("/v1/health").json() == {"status": "ok", "database": "connected"}
    assert client.get("/v1/categories").status_code == 200
    assert client.get("/v1/authors").status_code == 200


def test_registration_login_and_member_ownership(client):
    response = client.post("/v1/members", json={
        "regNo":"CS/001/2026", "fullName":"Test Student", "email":"student@example.com", "password":"StudentPass123!"
    })
    assert response.status_code == 201
    member_id = response.json()["id"]
    login = client.post("/v1/auth/login", json={"email":"student@example.com", "password":"StudentPass123!"})
    assert login.status_code == 200
    token = login.json()["token"]
    assert login.json()["role"] == "member"
    assert client.get(f"/v1/members/{member_id}", headers=auth(token)).status_code == 200
    assert client.get(f"/v1/members/{member_id + 1}", headers=auth(token)).status_code == 403


def test_librarian_only_book_management(client):
    token = create_librarian(client)
    category = client.post("/v1/categories", headers=auth(token), json={"name":"Computing"})
    assert category.status_code == 201
    author = client.post("/v1/authors", headers=auth(token), json={"name":"Ada Lovelace"})
    assert author.status_code == 201
    book = client.post("/v1/books", headers=auth(token), json={
        "isbn":"9780000000011", "title":"Introduction to Algorithms", "categoryId":category.json()["id"],
        "authorIds":[author.json()["id"]], "totalCopies":2
    })
    assert book.status_code == 201
    assert book.json()["availableCopies"] == 2
    assert client.get("/v1/books", headers=auth(token)).json()["meta"]["total"] == 1
    assert client.get("/v1/books/1", headers=auth(token)).status_code == 200


def test_borrow_return_and_auto_fine(client):
    token = create_librarian(client)
    student = client.post("/v1/members", json={
        "regNo":"CS/002/2026", "fullName":"Borrower", "email":"borrower@example.com", "password":"StudentPass123!"
    }).json()
    book = client.post("/v1/books", headers=auth(token), json={"title":"Data Structures", "totalCopies":1}).json()
    student_login = client.post("/v1/auth/login", json={"email":"borrower@example.com", "password":"StudentPass123!"}).json()
    student_headers = auth(student_login["token"])
    loan = client.post("/v1/loans", headers=student_headers, json={"bookId":book["id"], "memberId":student["id"]})
    assert loan.status_code == 201
    assert loan.json()["status"] == "active"
    assert client.get(f"/v1/books/{book['id']}", headers=auth(token)).json()["availableCopies"] == 0
    returned = client.post(f"/v1/loans/{loan.json()['id']}/return", headers=student_headers)
    assert returned.status_code == 200
    assert returned.json()["status"] == "returned"


def test_permission_and_error_contract(client):
    token = create_librarian(client)
    student = client.post("/v1/members", json={
        "regNo":"CS/003/2026", "fullName":"Member", "email":"member@example.com", "password":"StudentPass123!"
    }).json()
    member_token = client.post("/v1/auth/login", json={"email":"member@example.com", "password":"StudentPass123!"}).json()["token"]
    denied = client.post("/v1/books", headers=auth(member_token), json={"title":"Not allowed"})
    assert denied.status_code == 403
    missing = client.get("/v1/books/999", headers=auth(token))
    assert missing.status_code == 404
    assert set(missing.json()) == {"code", "message"}


def test_every_required_operation_is_registered(client):
    schema = client.get("/openapi.json").json()
    operation_ids = {
        operation["operationId"]
        for path_item in schema["paths"].values()
        for operation in path_item.values()
        if isinstance(operation, dict) and "operationId" in operation
    }
    expected = {
        "checkHealth", "login", "listBooks", "createBook", "getBook", "replaceBook", "updateBook", "deleteBook",
        "listMembers", "registerMember", "getMember", "updateMember", "deactivateMember", "listLoans", "borrowBook",
        "getLoan", "returnLoan", "renewLoan", "listReservations", "createReservation", "getReservation", "cancelReservation",
        "listFines", "getFine", "calculateFine", "payFine", "listCategories", "createCategory", "getCategory", "listAuthors",
        "createAuthor", "getAuthor", "listNotifications", "sendNotification", "lookupBookByIsbn", "verifyStudentEnrollment",
        "initiateMpesaPayment", "getBookRecommendations", "searchBooks", "sendEmailNotification", "sendSmsNotification",
        "forecastBookDemand", "suggestBookCategories", "chatWithLibraryAssistant"
    }
    assert expected <= operation_ids
    assert len(expected) == 44


def test_fine_calculation_and_payment(client):
    from datetime import date, timedelta
    from app.database import SessionLocal
    from app.models import Loan

    librarian_token = create_librarian(client)
    student = client.post("/v1/members", json={
        "regNo":"CS/004/2026", "fullName":"Fine Demo Student", "email":"fine@example.com", "password":"StudentPass123!"
    }).json()
    book = client.post("/v1/books", headers=auth(librarian_token), json={"title":"Networks", "totalCopies":1}).json()
    student_token = client.post("/v1/auth/login", json={"email":"fine@example.com", "password":"StudentPass123!"}).json()["token"]
    loan = client.post("/v1/loans", headers=auth(student_token), json={"bookId":book["id"], "memberId":student["id"]}).json()

    db = SessionLocal()
    try:
        stored_loan = db.get(Loan, loan["id"])
        stored_loan.due_date = date.today() - timedelta(days=2)
        db.commit()
    finally:
        db.close()

    calculated = client.post("/v1/fines/calculate", headers=auth(student_token), json={"loanId":loan["id"]})
    assert calculated.status_code == 200
    assert calculated.json()["daysOverdue"] == 2
    assert calculated.json()["amount"] == 20.0

    fines = client.get("/v1/fines", headers=auth(student_token)).json()["data"]
    assert len(fines) == 1
    fine_id = fines[0]["id"]
    payment = client.post(f"/v1/fines/{fine_id}/pay", headers=auth(student_token), json={"mpesaReceipt":"DEMO-RECEIPT-01"})
    assert payment.status_code == 200
    assert payment.json()["status"] == "paid"
    assert payment.json()["mpesaReceipt"] == "DEMO-RECEIPT-01"


def test_lecturer_path_and_method_contract(client):
    paths = client.get("/openapi.json").json()["paths"]
    actual = {
        (method.upper(), path)
        for path, path_item in paths.items()
        for method, operation in path_item.items()
        if isinstance(operation, dict) and "operationId" in operation
    }
    expected = {
        ("GET", "/health"), ("POST", "/auth/login"), ("GET", "/books"), ("POST", "/books"),
        ("GET", "/books/{bookId}"), ("PUT", "/books/{bookId}"), ("PATCH", "/books/{bookId}"), ("DELETE", "/books/{bookId}"),
        ("GET", "/members"), ("POST", "/members"), ("GET", "/members/{memberId}"), ("PATCH", "/members/{memberId}"),
        ("POST", "/members/{memberId}/deactivate"), ("GET", "/loans"), ("POST", "/loans"), ("GET", "/loans/{loanId}"),
        ("POST", "/loans/{loanId}/return"), ("POST", "/loans/{loanId}/renew"), ("GET", "/reservations"),
        ("POST", "/reservations"), ("GET", "/reservations/{reservationId}"), ("DELETE", "/reservations/{reservationId}"),
        ("GET", "/fines"), ("GET", "/fines/{fineId}"), ("POST", "/fines/calculate"), ("POST", "/fines/{fineId}/pay"),
        ("GET", "/categories"), ("POST", "/categories"), ("GET", "/categories/{categoryId}"),
        ("GET", "/authors"), ("POST", "/authors"), ("GET", "/authors/{authorId}"),
        ("GET", "/notifications"), ("POST", "/notifications"), ("GET", "/external/isbn/{isbn}"),
        ("GET", "/external/students/verify"), ("POST", "/payments/mpesa/initiate"),
        ("GET", "/ai/recommendations/{memberId}"), ("GET", "/ai/search"),
        ("POST", "/notifications/email"), ("POST", "/notifications/sms"), ("GET", "/ai/forecast/demand"),
        ("POST", "/ai/categorize"), ("POST", "/ai/chat"),
    }
    assert actual == expected
