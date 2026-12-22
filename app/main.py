from __future__ import annotations

import re
import secrets
import uuid
from datetime import date, datetime, timedelta
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Any

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.openapi.utils import get_openapi
from sqlalchemy import func, or_, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db, init_db
from app.models import Author, Book, Category, Fine, Loan, Member, Notification, Reservation, utcnow
from app.schemas import (
    AuthorCreate, BookCreate, BookPatch, CategorizeRequest, CategoryCreate, ChatRequest,
    EmailNotificationCreate, FinePay, LoanCreate, LoanFineCalculate, LoginRequest,
    MemberCreate, MemberPatch, MpesaInitiate, NotificationCreate, ReservationCreate,
    SmsNotificationCreate, HealthOut, LoginOut, ErrorOut, BookOut, BookListOut, MemberOut, MemberListOut,
    LoanOut, LoanListOut, ReservationOut, ReservationListOut, FineOut, FineListOut, FineCalculationOut,
    CategoryOut, AuthorOut, AuthorListOut, NotificationOut, NotificationListOut, MpesaInitiateOut,
    DemandForecastOut, CategorizeResponseOut, ChatResponseOut, StudentVerifyResponse,
)
from app.security import (
    create_access_token, get_current_member, hash_password, require_librarian, verify_password,
)

@asynccontextmanager
async def lifespan(application: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Contract-first FastAPI implementation for the Kisii University Library Management System.",
    docs_url="/docs",
    redoc_url="/redoc",
    servers=[{"url": "http://localhost:3000/v1", "description": "Local development server"}],
    lifespan=lifespan,
)


def contract_openapi():
    """Expose paths relative to the canonical /v1 server base, as the lecturer contract does."""
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=app.title, version=app.version, description=app.description,
        routes=app.routes, servers=app.servers,
    )
    schema["paths"] = {
        path.removeprefix("/v1"): item if path.startswith("/v1/") else item
        for path, item in schema["paths"].items()
    }
    # Runtime validation errors are normalized to the lecturer contract's 400 Error object.
    for path_item in schema["paths"].values():
        for operation in path_item.values():
            if isinstance(operation, dict) and isinstance(operation.get("responses"), dict):
                operation["responses"].pop("422", None)
    app.openapi_schema = schema
    return app.openapi_schema


app.openapi = contract_openapi


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    status = exc.status_code
    code_map = {400: "BAD_REQUEST", 401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 409: "CONFLICT", 503: "SERVICE_UNAVAILABLE"}
    if isinstance(exc.detail, dict):
        payload = {"code": exc.detail.get("code", code_map.get(status, "ERROR")), "message": exc.detail.get("message", "The request could not be completed")}
    else:
        payload = {"code": code_map.get(status, "ERROR"), "message": str(exc.detail)}
    return JSONResponse(status_code=status, content=payload, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    messages = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", []) if part != "body")
        messages.append(f"{location}: {error.get('msg', 'Invalid value')}" if location else error.get("msg", "Invalid value"))
    return JSONResponse(status_code=400, content={"code": "BAD_REQUEST", "message": "; ".join(messages) or "The request is invalid"})


_ERROR_DESCRIPTIONS = {
    400: "The request is invalid",
    401: "Missing or invalid bearer token",
    403: "The caller is not allowed to perform this operation",
    404: "The requested resource does not exist",
    409: "The request conflicts with the current resource state",
    503: "The service or a required dependency is temporarily unavailable",
}

def error_responses(*status_codes: int) -> dict[int, dict[str, Any]]:
    return {
        status: {"model": ErrorOut, "description": _ERROR_DESCRIPTIONS[status]}
        for status in status_codes
    }


def fail(status: int, code: str, message: str) -> None:
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


def page_result(items: list[Any], page: int, limit: int, total: int) -> dict[str, Any]:
    return {"data": items, "meta": {"page": page, "limit": limit, "total": total}}


def member_json(member: Member) -> dict[str, Any]:
    return {
        "id": member.id, "regNo": member.reg_no, "fullName": member.full_name,
        "email": member.email, "phone": member.phone, "memberType": member.member_type,
        "isActive": member.is_active,
    }


def book_json(book: Book) -> dict[str, Any]:
    return {
        "id": book.id, "isbn": book.isbn, "title": book.title,
        "description": book.description, "publisher": book.publisher,
        "publishedYear": book.published_year, "categoryId": book.category_id,
        "authorIds": [author.id for author in book.authors],
        "totalCopies": book.total_copies, "availableCopies": book.available_copies,
    }


def loan_status(loan: Loan) -> str:
    if loan.returned_at is not None:
        return "returned"
    return "overdue" if loan.due_date < date.today() else "active"


def loan_json(loan: Loan) -> dict[str, Any]:
    return {
        "id": loan.id, "bookId": loan.book_id, "memberId": loan.member_id,
        "borrowedAt": loan.borrowed_at, "dueDate": loan.due_date,
        "returnedAt": loan.returned_at, "renewalCount": loan.renewal_count,
        "status": loan_status(loan),
    }


def reservation_json(reservation: Reservation) -> dict[str, Any]:
    return {
        "id": reservation.id, "bookId": reservation.book_id, "memberId": reservation.member_id,
        "reservedAt": reservation.reserved_at, "expiresAt": reservation.expires_at,
        "status": reservation.status,
    }


def fine_json(fine: Fine) -> dict[str, Any]:
    return {
        "id": fine.id, "loanId": fine.loan_id, "memberId": fine.member_id,
        "amount": float(fine.amount), "reason": fine.reason, "status": fine.status,
        "issuedAt": fine.issued_at, "paidAt": fine.paid_at, "mpesaReceipt": fine.mpesa_receipt,
    }


def notification_json(notification: Notification) -> dict[str, Any]:
    return {
        "id": notification.id, "memberId": notification.member_id,
        "channel": notification.channel, "subject": notification.subject,
        "message": notification.message, "status": notification.status,
        "sentAt": notification.sent_at,
    }


def get_book_or_404(db: Session, book_id: int) -> Book:
    book = db.get(Book, book_id)
    if book is None:
        fail(404, "NOT_FOUND", f"Book {book_id} was not found")
    return book


def get_member_or_404(db: Session, member_id: int) -> Member:
    member = db.get(Member, member_id)
    if member is None:
        fail(404, "NOT_FOUND", f"Member {member_id} was not found")
    return member


def get_loan_or_404(db: Session, loan_id: int) -> Loan:
    loan = db.get(Loan, loan_id)
    if loan is None:
        fail(404, "NOT_FOUND", f"Loan {loan_id} was not found")
    return loan


def get_fine_or_404(db: Session, fine_id: int) -> Fine:
    fine = db.get(Fine, fine_id)
    if fine is None:
        fail(404, "NOT_FOUND", f"Fine {fine_id} was not found")
    return fine


def ensure_member_accounting_access(owner_id: int, current: Member, status_code: int = 403) -> None:
    if current.role != "librarian" and current.id != owner_id:
        if status_code == 404:
            fail(404, "NOT_FOUND", "The requested resource was not found")
        if status_code == 400:
            fail(400, "BAD_REQUEST", "The requested member does not match the authenticated account")
        fail(403, "FORBIDDEN", "You are not allowed to access this member's resource")


def check_member_eligibility(db: Session, member: Member) -> None:
    if not member.is_active:
        fail(403, "FORBIDDEN", "The member account is inactive")
    unpaid = db.query(Fine).filter(Fine.member_id == member.id, Fine.status == "unpaid").count()
    if unpaid:
        fail(409, "CONFLICT", "The member has unpaid fines and cannot borrow another book")


def validate_book_relations(db: Session, category_id: int | None, author_ids: list[int]) -> list[Author]:
    if category_id is not None and db.get(Category, category_id) is None:
        fail(404, "NOT_FOUND", f"Category {category_id} was not found")
    authors = db.query(Author).filter(Author.id.in_(author_ids)).all() if author_ids else []
    if len(authors) != len(set(author_ids)):
        fail(404, "NOT_FOUND", "One or more authors were not found")
    return authors


def create_fine_for_loan(db: Session, loan: Loan, as_of: date) -> tuple[int, float]:
    days_overdue = max(0, (as_of - loan.due_date).days)
    amount = round(days_overdue * settings.fine_per_day, 2)
    if amount > 0:
        fine = db.query(Fine).filter(Fine.loan_id == loan.id, Fine.reason == "overdue").first()
        if fine is None:
            fine = Fine(loan_id=loan.id, member_id=loan.member_id, amount=Decimal(str(amount)), reason="overdue", status="unpaid")
            db.add(fine)
        elif fine.status == "unpaid":
            fine.amount = Decimal(str(amount))
    return days_overdue, amount


def queue_notification(db: Session, member_id: int, channel: str, message: str, subject: str | None = None) -> Notification:
    get_member_or_404(db, member_id)
    item = Notification(member_id=member_id, channel=channel, subject=subject, message=message, status="pending")
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


# SYSTEM AND AUTH -----------------------------------------------------------------

@app.get("/v1/health", tags=["System"], operation_id="checkHealth", response_model=HealthOut, responses=error_responses(503))
def check_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception:
        fail(503, "SERVICE_UNAVAILABLE", "The database is unavailable")


@app.post("/v1/auth/login", tags=["Auth"], operation_id="login", response_model=LoginOut, responses=error_responses(400, 401))
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    member = db.query(Member).filter(func.lower(Member.email) == payload.email.lower()).first()
    if member is None or not member.is_active or not verify_password(payload.password, member.password_hash):
        fail(401, "UNAUTHORIZED", "Email or password is incorrect")
    return {"token": create_access_token(member), "memberId": member.id, "role": member.role}


# BOOKS ---------------------------------------------------------------------------

@app.get("/v1/books", tags=["Books"], operation_id="listBooks", response_model=BookListOut, responses=error_responses(401))
def list_books(
    q: str | None = None, category_id: int | None = Query(default=None, alias="categoryId"),
    page: int = Query(default=1, ge=1), limit: int = Query(default=20, ge=1, le=100),
    sort: str | None = None, db: Session = Depends(get_db), current: Member = Depends(get_current_member),
):
    query = db.query(Book)
    if q:
        term = f"%{q.strip()}%"
        query = query.outerjoin(Book.authors).filter(or_(Book.title.ilike(term), Book.isbn.ilike(term), Author.name.ilike(term))).distinct()
    if category_id is not None:
        query = query.filter(Book.category_id == category_id)
    total = query.count()
    sortable = {"id": Book.id, "title": Book.title, "isbn": Book.isbn, "publishedYear": Book.published_year, "published_year": Book.published_year}
    if sort:
        descending = sort.startswith("-")
        key = sort[1:] if descending else sort
        column = sortable.get(key)
        if column is None:
            fail(400, "BAD_REQUEST", "Unsupported sort field. Use id, title, isbn or publishedYear")
        query = query.order_by(column.desc() if descending else column.asc())
    else:
        query = query.order_by(Book.id.asc())
    books = query.offset((page - 1) * limit).limit(limit).all()
    return page_result([book_json(book) for book in books], page, limit, total)


@app.post("/v1/books", tags=["Books"], status_code=201, operation_id="createBook", response_model=BookOut, responses=error_responses(400, 401, 403, 409))
def create_book(payload: BookCreate, db: Session = Depends(get_db), current: Member = Depends(require_librarian)):
    if payload.isbn and db.query(Book).filter(Book.isbn == payload.isbn).first():
        fail(409, "CONFLICT", "A book with this ISBN already exists")
    authors = validate_book_relations(db, payload.category_id, payload.author_ids)
    book = Book(
        isbn=payload.isbn, title=payload.title, description=payload.description,
        publisher=payload.publisher, published_year=payload.published_year,
        category_id=payload.category_id, total_copies=payload.total_copies,
        available_copies=payload.total_copies, authors=authors,
    )
    db.add(book)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        fail(409, "CONFLICT", "The book conflicts with an existing ISBN or record")
    db.refresh(book)
    return book_json(book)


@app.get("/v1/books/{bookId}", tags=["Books"], operation_id="getBook", response_model=BookOut, responses=error_responses(404, 401))
def get_book(bookId: int, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    return book_json(get_book_or_404(db, bookId))


@app.put("/v1/books/{bookId}", tags=["Books"], operation_id="replaceBook", response_model=BookOut, responses=error_responses(400, 403, 404, 401))
def replace_book(bookId: int, payload: BookCreate, db: Session = Depends(get_db), current: Member = Depends(require_librarian)):
    book = get_book_or_404(db, bookId)
    if payload.isbn and db.query(Book).filter(Book.isbn == payload.isbn, Book.id != bookId).first():
        fail(409, "CONFLICT", "A different book already uses this ISBN")
    validate_book_relations(db, payload.category_id, payload.author_ids)
    borrowed = book.total_copies - book.available_copies
    if payload.total_copies < borrowed:
        fail(409, "CONFLICT", "Total copies cannot be lower than the number currently on loan")
    book.isbn, book.title, book.description = payload.isbn, payload.title, payload.description
    book.publisher, book.published_year, book.category_id = payload.publisher, payload.published_year, payload.category_id
    book.total_copies, book.available_copies = payload.total_copies, payload.total_copies - borrowed
    book.authors = validate_book_relations(db, payload.category_id, payload.author_ids)
    db.commit(); db.refresh(book)
    return book_json(book)


@app.patch("/v1/books/{bookId}", tags=["Books"], operation_id="updateBook", response_model=BookOut, responses=error_responses(400, 403, 404, 401, 409))
def update_book(bookId: int, payload: BookPatch, db: Session = Depends(get_db), current: Member = Depends(require_librarian)):
    book = get_book_or_404(db, bookId)
    values = payload.model_dump(exclude_unset=True)
    if values.get("category_id") is not None and db.get(Category, values["category_id"]) is None:
        fail(404, "NOT_FOUND", f"Category {values['category_id']} was not found")
    borrowed = book.total_copies - book.available_copies
    if "total_copies" in values and values["total_copies"] is not None:
        if values["total_copies"] < borrowed:
            fail(409, "CONFLICT", "Total copies cannot be lower than the number currently on loan")
        book.available_copies = values["total_copies"] - borrowed
    for name, value in values.items():
        if name == "total_copies":
            book.total_copies = value
        else:
            setattr(book, name, value)
    db.commit(); db.refresh(book)
    return book_json(book)


@app.delete("/v1/books/{bookId}", tags=["Books"], status_code=204, operation_id="deleteBook", responses=error_responses(403, 404, 409, 401))
def delete_book(bookId: int, db: Session = Depends(get_db), current: Member = Depends(require_librarian)):
    book = get_book_or_404(db, bookId)
    active = db.query(Loan).filter(Loan.book_id == bookId, Loan.returned_at.is_(None)).count()
    if active:
        fail(409, "CONFLICT", "A book cannot be removed while copies are on loan")
    db.delete(book); db.commit()
    return Response(status_code=204)


# MEMBERS -------------------------------------------------------------------------

@app.get("/v1/members", tags=["Members"], operation_id="listMembers", response_model=MemberListOut, responses=error_responses(403, 401))
def list_members(page: int = Query(default=1, ge=1), limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db), current: Member = Depends(require_librarian)):
    query = db.query(Member).order_by(Member.id.asc())
    total = query.count(); members = query.offset((page - 1) * limit).limit(limit).all()
    return page_result([member_json(member) for member in members], page, limit, total)


@app.post("/v1/members", tags=["Members"], status_code=201, operation_id="registerMember", response_model=MemberOut, responses=error_responses(400, 409))
def register_member(payload: MemberCreate, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.query(Member).filter(or_(func.lower(Member.email) == email, Member.reg_no == payload.reg_no)).first():
        fail(409, "CONFLICT", "The registration number or email is already registered")
    password = payload.password or secrets.token_urlsafe(24)
    member = Member(reg_no=payload.reg_no, full_name=payload.full_name, email=email, phone=payload.phone,
                    member_type=payload.member_type, role="member", password_hash=hash_password(password))
    db.add(member)
    try:
        db.commit()
    except IntegrityError:
        db.rollback(); fail(409, "CONFLICT", "The registration number or email is already registered")
    db.refresh(member)
    return member_json(member)


@app.get("/v1/members/{memberId}", tags=["Members"], operation_id="getMember", response_model=MemberOut, responses=error_responses(403, 404, 401))
def get_member(memberId: int, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    ensure_member_accounting_access(memberId, current)
    return member_json(get_member_or_404(db, memberId))


@app.patch("/v1/members/{memberId}", tags=["Members"], operation_id="updateMember", response_model=MemberOut, responses=error_responses(400, 403, 404, 401, 409))
def update_member(memberId: int, payload: MemberPatch, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    ensure_member_accounting_access(memberId, current)
    member = get_member_or_404(db, memberId)
    values = payload.model_dump(exclude_unset=True)
    if "email" in values and values["email"]:
        values["email"] = values["email"].lower()
        exists = db.query(Member).filter(func.lower(Member.email) == values["email"], Member.id != memberId).first()
        if exists: fail(409, "CONFLICT", "That email address is already in use")
    for name, value in values.items(): setattr(member, name, value)
    db.commit(); db.refresh(member)
    return member_json(member)


@app.post("/v1/members/{memberId}/deactivate", tags=["Members"], operation_id="deactivateMember", response_model=MemberOut, responses=error_responses(403, 404, 401))
def deactivate_member(memberId: int, db: Session = Depends(get_db), current: Member = Depends(require_librarian)):
    member = get_member_or_404(db, memberId)
    member.is_active = False
    db.commit(); db.refresh(member)
    return member_json(member)


# LOANS ---------------------------------------------------------------------------

@app.get("/v1/loans", tags=["Loans"], operation_id="listLoans", response_model=LoanListOut, responses=error_responses(401))
def list_loans(member_id: int | None = Query(default=None, alias="memberId"), status: str | None = None,
               page: int = Query(default=1, ge=1), limit: int = Query(default=20, ge=1, le=100),
               db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    if status is not None and status not in {"active", "returned", "overdue"}:
        fail(400, "BAD_REQUEST", "status must be active, returned or overdue")
    query = db.query(Loan)
    if current.role != "librarian": query = query.filter(Loan.member_id == current.id)
    elif member_id is not None: query = query.filter(Loan.member_id == member_id)
    rows = query.order_by(Loan.id.desc()).all()
    if status: rows = [row for row in rows if loan_status(row) == status]
    total = len(rows); rows = rows[(page - 1) * limit:page * limit]
    return page_result([loan_json(row) for row in rows], page, limit, total)


@app.post("/v1/loans", tags=["Loans"], status_code=201, operation_id="borrowBook", response_model=LoanOut, responses=error_responses(400, 404, 409, 401))
def borrow_book(payload: LoanCreate, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    if current.role != "librarian" and payload.member_id != current.id:
        fail(400, "BAD_REQUEST", "Members may only borrow books for their own account")
    member = get_member_or_404(db, payload.member_id)
    check_member_eligibility(db, member)
    book = get_book_or_404(db, payload.book_id)
    if book.available_copies <= 0:
        fail(409, "CONFLICT", "No copies of this book are currently available")
    duplicate = db.query(Loan).filter(Loan.book_id == book.id, Loan.member_id == member.id, Loan.returned_at.is_(None)).first()
    if duplicate:
        fail(409, "CONFLICT", "This member already has an active loan for this book")
    loan = Loan(book_id=book.id, member_id=member.id, due_date=date.today() + timedelta(days=settings.loan_period_days), status="active")
    book.available_copies -= 1
    db.add(loan); db.commit(); db.refresh(loan)
    return loan_json(loan)


@app.get("/v1/loans/{loanId}", tags=["Loans"], operation_id="getLoan", response_model=LoanOut, responses=error_responses(403, 404, 401))
def get_loan(loanId: int, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    loan = get_loan_or_404(db, loanId); ensure_member_accounting_access(loan.member_id, current)
    return loan_json(loan)


@app.post("/v1/loans/{loanId}/return", tags=["Loans"], operation_id="returnLoan", response_model=LoanOut, responses=error_responses(404, 409, 401))
def return_loan(loanId: int, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    loan = get_loan_or_404(db, loanId); ensure_member_accounting_access(loan.member_id, current, status_code=404)
    if loan.returned_at is not None:
        fail(409, "CONFLICT", "This loan has already been returned")
    returned_at = utcnow(); loan.returned_at = returned_at; loan.status = "returned"
    book = get_book_or_404(db, loan.book_id); book.available_copies = min(book.total_copies, book.available_copies + 1)
    create_fine_for_loan(db, loan, returned_at.date())
    db.commit(); db.refresh(loan)
    return loan_json(loan)


@app.post("/v1/loans/{loanId}/renew", tags=["Loans"], operation_id="renewLoan", response_model=LoanOut, responses=error_responses(404, 409, 401))
def renew_loan(loanId: int, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    loan = get_loan_or_404(db, loanId); ensure_member_accounting_access(loan.member_id, current, status_code=404)
    if loan.returned_at is not None:
        fail(409, "CONFLICT", "A returned loan cannot be renewed")
    if loan.renewal_count >= settings.max_renewals:
        fail(409, "CONFLICT", "The renewal limit has been reached")
    competing = db.query(Reservation).filter(Reservation.book_id == loan.book_id, Reservation.member_id != loan.member_id, Reservation.status.in_(["waiting", "ready"])).first()
    if competing:
        fail(409, "CONFLICT", "Another member is waiting for this book")
    start = max(loan.due_date, date.today())
    loan.due_date = start + timedelta(days=settings.loan_period_days)
    loan.renewal_count += 1; loan.status = "active"
    db.commit(); db.refresh(loan)
    return loan_json(loan)


# RESERVATIONS --------------------------------------------------------------------

@app.get("/v1/reservations", tags=["Reservations"], operation_id="listReservations", response_model=ReservationListOut, responses=error_responses(401))
def list_reservations(page: int = Query(default=1, ge=1), limit: int = Query(default=20, ge=1, le=100),
                      db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    query = db.query(Reservation)
    if current.role != "librarian": query = query.filter(Reservation.member_id == current.id)
    query = query.order_by(Reservation.id.desc())
    total = query.count(); rows = query.offset((page - 1) * limit).limit(limit).all()
    return page_result([reservation_json(row) for row in rows], page, limit, total)


@app.post("/v1/reservations", tags=["Reservations"], status_code=201, operation_id="createReservation", response_model=ReservationOut, responses=error_responses(400, 404, 409, 401))
def create_reservation(payload: ReservationCreate, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    if current.role != "librarian" and payload.member_id != current.id:
        fail(400, "BAD_REQUEST", "Members may only reserve books for their own account")
    member = get_member_or_404(db, payload.member_id); check_member_eligibility(db, member)
    book = get_book_or_404(db, payload.book_id)
    existing = db.query(Reservation).filter(Reservation.book_id == book.id, Reservation.member_id == member.id, Reservation.status.in_(["waiting", "ready"])).first()
    if existing: fail(409, "CONFLICT", "This member already has an active reservation for this book")
    available = book.available_copies > 0
    item = Reservation(book_id=book.id, member_id=member.id, status="ready" if available else "waiting",
                       expires_at=utcnow() + timedelta(days=2) if available else None)
    db.add(item); db.commit(); db.refresh(item)
    return reservation_json(item)


@app.get("/v1/reservations/{reservationId}", tags=["Reservations"], operation_id="getReservation", response_model=ReservationOut, responses=error_responses(404, 401))
def get_reservation(reservationId: int, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    item = db.get(Reservation, reservationId)
    if item is None: fail(404, "NOT_FOUND", f"Reservation {reservationId} was not found")
    ensure_member_accounting_access(item.member_id, current, status_code=404)
    return reservation_json(item)


@app.delete("/v1/reservations/{reservationId}", tags=["Reservations"], status_code=204, operation_id="cancelReservation", responses=error_responses(404, 401))
def cancel_reservation(reservationId: int, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    item = db.get(Reservation, reservationId)
    if item is None: fail(404, "NOT_FOUND", f"Reservation {reservationId} was not found")
    ensure_member_accounting_access(item.member_id, current, status_code=404)
    if item.status not in {"fulfilled", "cancelled"}:
        item.status = "cancelled"
        db.commit()
    return Response(status_code=204)


# FINES AND PAYMENTS --------------------------------------------------------------

@app.get("/v1/fines", tags=["Fines"], operation_id="listFines", response_model=FineListOut, responses=error_responses(401))
def list_fines(status: str | None = None, page: int = Query(default=1, ge=1), limit: int = Query(default=20, ge=1, le=100),
               db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    if status is not None and status not in {"unpaid", "paid"}: fail(400, "BAD_REQUEST", "status must be unpaid or paid")
    query = db.query(Fine)
    if current.role != "librarian": query = query.filter(Fine.member_id == current.id)
    if status: query = query.filter(Fine.status == status)
    query = query.order_by(Fine.id.desc())
    total = query.count(); rows = query.offset((page - 1) * limit).limit(limit).all()
    return page_result([fine_json(row) for row in rows], page, limit, total)


@app.get("/v1/fines/{fineId}", tags=["Fines"], operation_id="getFine", response_model=FineOut, responses=error_responses(404, 401))
def get_fine(fineId: int, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    fine = get_fine_or_404(db, fineId); ensure_member_accounting_access(fine.member_id, current, status_code=404)
    return fine_json(fine)


@app.post("/v1/fines/calculate", tags=["Fines"], operation_id="calculateFine", response_model=FineCalculationOut, responses=error_responses(404, 401))
def calculate_fine(payload: LoanFineCalculate, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    loan = get_loan_or_404(db, payload.loan_id); ensure_member_accounting_access(loan.member_id, current, status_code=404)
    as_of = loan.returned_at.date() if loan.returned_at else date.today()
    days, amount = create_fine_for_loan(db, loan, as_of)
    db.commit()
    return {"loanId": loan.id, "daysOverdue": days, "amount": amount}


@app.post("/v1/fines/{fineId}/pay", tags=["Fines"], operation_id="payFine", response_model=FineOut, responses=error_responses(404, 409, 401))
def pay_fine(fineId: int, payload: FinePay | None = None, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    fine = get_fine_or_404(db, fineId); ensure_member_accounting_access(fine.member_id, current, status_code=404)
    if fine.status == "paid": fail(409, "CONFLICT", "This fine has already been paid")
    fine.status = "paid"; fine.paid_at = utcnow()
    fine.mpesa_receipt = payload.mpesa_receipt if payload and payload.mpesa_receipt else f"MANUAL-{uuid.uuid4().hex[:10].upper()}"
    db.commit(); db.refresh(fine)
    return fine_json(fine)


@app.post("/v1/payments/mpesa/initiate", tags=["External"], status_code=202, operation_id="initiateMpesaPayment", response_model=MpesaInitiateOut, responses=error_responses(400, 401))
def initiate_mpesa(payload: MpesaInitiate, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    fine = db.get(Fine, payload.fine_id)
    if fine is None: fail(400, "BAD_REQUEST", f"Fine {payload.fine_id} was not found")
    ensure_member_accounting_access(fine.member_id, current, status_code=400)
    if fine.status == "paid": fail(400, "BAD_REQUEST", "This fine has already been paid")
    if settings.mpesa_mode.lower() != "mock":
        fail(503, "SERVICE_UNAVAILABLE", "The live M-Pesa adapter is not configured. Use MPESA_MODE=mock for local demonstration.")
    return {"checkoutRequestId": f"LOCAL-{uuid.uuid4().hex[:16].upper()}"}


# CATEGORIES AND AUTHORS ----------------------------------------------------------

@app.get("/v1/categories", tags=["Categories"], operation_id="listCategories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    rows = db.query(Category).order_by(Category.name.asc()).all()
    return [{"id": row.id, "name": row.name, "description": row.description} for row in rows]


@app.post("/v1/categories", tags=["Categories"], status_code=201, operation_id="createCategory", response_model=CategoryOut, responses=error_responses(400, 409, 401))
def create_category(payload: CategoryCreate, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    if db.query(Category).filter(func.lower(Category.name) == payload.name.lower()).first():
        fail(409, "CONFLICT", "A category with this name already exists")
    row = Category(name=payload.name, description=payload.description); db.add(row)
    db.commit(); db.refresh(row)
    return {"id": row.id, "name": row.name, "description": row.description}


@app.get("/v1/categories/{categoryId}", tags=["Categories"], operation_id="getCategory", response_model=CategoryOut, responses=error_responses(404))
def get_category(categoryId: int, db: Session = Depends(get_db)):
    row = db.get(Category, categoryId)
    if row is None: fail(404, "NOT_FOUND", f"Category {categoryId} was not found")
    return {"id": row.id, "name": row.name, "description": row.description}


@app.get("/v1/authors", tags=["Authors"], operation_id="listAuthors", response_model=AuthorListOut, responses=error_responses(400))
def list_authors(page: int = Query(default=1, ge=1), limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)):
    query = db.query(Author).order_by(Author.name.asc()); total = query.count()
    rows = query.offset((page - 1) * limit).limit(limit).all()
    return page_result([{"id": row.id, "name": row.name, "bio": row.bio} for row in rows], page, limit, total)


@app.post("/v1/authors", tags=["Authors"], status_code=201, operation_id="createAuthor", response_model=AuthorOut, responses=error_responses(400, 401))
def create_author(payload: AuthorCreate, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    if db.query(Author).filter(func.lower(Author.name) == payload.name.lower()).first(): fail(409, "CONFLICT", "An author with this name already exists")
    row = Author(name=payload.name, bio=payload.bio); db.add(row); db.commit(); db.refresh(row)
    return {"id": row.id, "name": row.name, "bio": row.bio}


@app.get("/v1/authors/{authorId}", tags=["Authors"], operation_id="getAuthor", response_model=AuthorOut, responses=error_responses(404))
def get_author(authorId: int, db: Session = Depends(get_db)):
    row = db.get(Author, authorId)
    if row is None: fail(404, "NOT_FOUND", f"Author {authorId} was not found")
    return {"id": row.id, "name": row.name, "bio": row.bio}


# NOTIFICATIONS -------------------------------------------------------------------

@app.get("/v1/notifications", tags=["Notifications"], operation_id="listNotifications", response_model=NotificationListOut, responses=error_responses(401))
def list_notifications(page: int = Query(default=1, ge=1), limit: int = Query(default=20, ge=1, le=100),
                       db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    query = db.query(Notification)
    if current.role != "librarian": query = query.filter(Notification.member_id == current.id)
    query = query.order_by(Notification.id.desc()); total = query.count()
    rows = query.offset((page - 1) * limit).limit(limit).all()
    return page_result([notification_json(row) for row in rows], page, limit, total)


@app.post("/v1/notifications", tags=["Notifications"], status_code=201, operation_id="sendNotification", response_model=NotificationOut, responses=error_responses(400, 403, 401))
def send_notification(payload: NotificationCreate, db: Session = Depends(get_db), current: Member = Depends(require_librarian)):
    return notification_json(queue_notification(db, payload.member_id, payload.channel, payload.message, payload.subject))


@app.post("/v1/notifications/email", tags=["Notifications"], status_code=202, operation_id="sendEmailNotification", response_model=NotificationOut, responses=error_responses(400, 401, 403, 404, 503))
def send_email_notification(payload: EmailNotificationCreate, db: Session = Depends(get_db), current: Member = Depends(require_librarian)):
    return notification_json(queue_notification(db, payload.member_id, "email", payload.message, payload.subject))


@app.post("/v1/notifications/sms", tags=["Notifications"], status_code=202, operation_id="sendSmsNotification", response_model=NotificationOut, responses=error_responses(400, 401, 403, 404, 503))
def send_sms_notification(payload: SmsNotificationCreate, db: Session = Depends(get_db), current: Member = Depends(require_librarian)):
    return notification_json(queue_notification(db, payload.member_id, "sms", payload.message))


# EXTERNAL INTEGRATIONS -----------------------------------------------------------

@app.get("/v1/external/isbn/{isbn}", tags=["External"], operation_id="lookupBookByIsbn", response_model=BookCreate, responses=error_responses(404, 401, 503))
def lookup_book_by_isbn(isbn: str, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    existing = db.query(Book).filter(Book.isbn == isbn).first()
    if existing:
        data = book_json(existing)
        data.pop("id", None); data.pop("availableCopies", None)
        return data
    try:
        response = httpx.get(settings.isbn_lookup_url, params={"bibkeys": f"ISBN:{isbn}", "format": "json", "jscmd": "data"}, timeout=4.0)
        response.raise_for_status()
        record = response.json().get(f"ISBN:{isbn}")
        if not record: fail(404, "NOT_FOUND", f"No external book record was found for ISBN {isbn}")
        published = str(record.get("publish_date", ""))
        year_match = re.search(r"(19|20)\d{2}", published)
        publishers = record.get("publishers", [])
        return {
            "isbn": isbn, "title": record.get("title", "Untitled"),
            "description": record.get("notes") if isinstance(record.get("notes"), str) else None,
            "publisher": publishers[0].get("name") if publishers else None,
            "publishedYear": int(year_match.group(0)) if year_match else None,
            "categoryId": None, "authorIds": [], "totalCopies": 1,
        }
    except HTTPException:
        raise
    except Exception:
        fail(503, "SERVICE_UNAVAILABLE", "The external ISBN lookup service is unavailable")


@app.get("/v1/external/students/verify", tags=["External"], operation_id="verifyStudentEnrollment", response_model=StudentVerifyResponse, responses=error_responses(404, 503))
def verify_student_enrollment(regNo: str = Query(..., min_length=1, max_length=30), db: Session = Depends(get_db)):
    if settings.student_registry_url:
        try:
            response = httpx.get(settings.student_registry_url, params={"regNo": regNo}, timeout=4.0)
            if response.status_code == 404: fail(404, "NOT_FOUND", "The student registry has no matching registration number")
            response.raise_for_status()
            data = response.json()
            return {"regNo": regNo, "enrolled": bool(data.get("enrolled", False))}
        except HTTPException:
            raise
        except Exception:
            fail(503, "SERVICE_UNAVAILABLE", "The student registry service is unavailable")
    # Local development adapter: checks synthetic member records, not the university's live registry.
    member = db.query(Member).filter(Member.reg_no == regNo, Member.is_active.is_(True)).first()
    return {"regNo": regNo, "enrolled": member is not None}


# AI-ASSISTED OPERATIONS ----------------------------------------------------------

def tokenize(value: str) -> set[str]:
    return {part.lower() for part in re.findall(r"[A-Za-z0-9]+", value) if len(part) > 2}


def search_books_by_terms(db: Session, q: str) -> list[Book]:
    terms = [term for term in tokenize(q)]
    if not terms:
        return []
    clauses = []
    for term in terms:
        like = f"%{term}%"
        clauses.extend([Book.title.ilike(like), Book.description.ilike(like), Book.publisher.ilike(like), Author.name.ilike(like)])
    return db.query(Book).outerjoin(Book.authors).filter(or_(*clauses)).distinct().order_by(Book.title.asc()).limit(50).all()


@app.get("/v1/ai/recommendations/{memberId}", tags=["AI"], operation_id="getBookRecommendations", response_model=list[BookOut], responses=error_responses(404, 401))
def get_book_recommendations(memberId: int, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    member = get_member_or_404(db, memberId); ensure_member_accounting_access(memberId, current, status_code=404)
    borrowed_category_ids = {row[0] for row in db.query(Book.category_id).join(Loan, Loan.book_id == Book.id).filter(Loan.member_id == memberId, Book.category_id.is_not(None)).distinct().all()}
    borrowed_ids = {row[0] for row in db.query(Loan.book_id).filter(Loan.member_id == memberId).all()}
    query = db.query(Book).filter(Book.available_copies > 0)
    if borrowed_category_ids: query = query.filter(Book.category_id.in_(borrowed_category_ids))
    if borrowed_ids: query = query.filter(~Book.id.in_(borrowed_ids))
    rows = query.order_by(Book.id.asc()).limit(10).all()
    if not rows:
        rows = db.query(Book).filter(Book.available_copies > 0).order_by(Book.id.asc()).limit(10).all()
    return [book_json(row) for row in rows]


@app.get("/v1/ai/search", tags=["AI"], operation_id="searchBooks", response_model=list[BookOut], responses=error_responses(400, 401))
def ai_search(q: str = Query(..., min_length=1), db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    rows = search_books_by_terms(db, q)
    return [book_json(row) for row in rows]


@app.get("/v1/ai/forecast/demand", tags=["AI"], operation_id="forecastBookDemand", response_model=list[DemandForecastOut], responses=error_responses(400, 401, 403, 503))
def forecast_demand(category_id: int | None = Query(default=None, alias="categoryId", ge=1),
                    horizon_days: int = Query(default=30, alias="horizonDays", ge=1, le=365),
                    db: Session = Depends(get_db), current: Member = Depends(require_librarian)):
    since = date.today() - timedelta(days=90)
    query = db.query(Book)
    if category_id is not None: query = query.filter(Book.category_id == category_id)
    books = query.order_by(Book.id.asc()).all()
    results = []
    for book in books:
        count = db.query(Loan).filter(Loan.book_id == book.id, Loan.borrowed_at >= datetime.combine(since, datetime.min.time())).count()
        estimated = round((count / 90.0) * horizon_days, 2)
        confidence = round(min(0.95, 0.35 + count / 30.0), 2)
        results.append({"bookId": book.id, "forecastPeriod": (date.today() + timedelta(days=horizon_days)).isoformat(), "estimatedLoans": estimated, "confidence": confidence})
    return results


@app.post("/v1/ai/categorize", tags=["AI"], operation_id="suggestBookCategories", response_model=CategorizeResponseOut, responses=error_responses(400, 401, 403, 503))
def categorize_book(payload: CategorizeRequest, db: Session = Depends(get_db), current: Member = Depends(require_librarian)):
    corpus = tokenize(" ".join([payload.title, payload.description or "", payload.publisher or "", *payload.author_names]))
    ranked = []
    for category in db.query(Category).all():
        category_terms = tokenize(category.name + " " + (category.description or ""))
        overlap = len(corpus & category_terms)
        if overlap:
            confidence = min(0.99, round(0.5 + 0.15 * overlap / max(1, len(category_terms)), 2))
            ranked.append({"categoryId": category.id, "name": category.name, "confidence": confidence})
    ranked.sort(key=lambda item: item["confidence"], reverse=True)
    return {"suggestions": ranked[:5]}


@app.post("/v1/ai/chat", tags=["AI"], operation_id="chatWithLibraryAssistant", response_model=ChatResponseOut, responses=error_responses(400, 401, 403, 503))
def chat_with_library(payload: ChatRequest, db: Session = Depends(get_db), current: Member = Depends(get_current_member)):
    matches = search_books_by_terms(db, payload.message)
    conversation_id = payload.conversation_id or str(uuid.uuid4())
    if matches:
        titles = ", ".join(book.title for book in matches[:5])
        answer = f"I found these potentially relevant catalogue titles: {titles}. Check availability in the catalogue before visiting the library."
        sources = [f"catalogue:book:{book.id}" for book in matches[:5]]
    else:
        answer = "I could not find a clear catalogue match. Try including a subject, title word, author name, or ISBN. For account, loan, reservation or payment changes, use the corresponding authenticated API operation."
        sources = ["library-catalogue"]
    return {"message": answer, "conversationId": conversation_id, "sources": sources}


@app.get("/", include_in_schema=False)
def root():
    return {"service": settings.app_name, "api": settings.api_prefix, "docs": "/docs", "health": "/v1/health"}
