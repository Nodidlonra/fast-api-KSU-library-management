from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class ContractModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class LoginRequest(ContractModel):
    email: EmailStr
    password: str = Field(min_length=1)


class MemberCreate(ContractModel):
    reg_no: str = Field(min_length=1, max_length=30)
    full_name: str = Field(min_length=1, max_length=150)
    email: EmailStr
    phone: str | None = None
    member_type: Literal["student", "staff"] = "student"
    password: str | None = Field(default=None, min_length=8, max_length=128)


class MemberPatch(ContractModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    email: EmailStr | None = None
    phone: str | None = None


class BookCreate(ContractModel):
    isbn: str | None = Field(default=None, max_length=20)
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    publisher: str | None = Field(default=None, max_length=150)
    published_year: int | None = None
    category_id: int | None = None
    author_ids: list[int] = Field(default_factory=list)
    total_copies: int = Field(default=1, ge=0)


class BookPatch(ContractModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    publisher: str | None = None
    published_year: int | None = None
    category_id: int | None = None
    total_copies: int | None = Field(default=None, ge=0)


class CategoryCreate(ContractModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None


class AuthorCreate(ContractModel):
    name: str = Field(min_length=1, max_length=150)
    bio: str | None = None


class LoanCreate(ContractModel):
    book_id: int = Field(gt=0)
    member_id: int = Field(gt=0)


class ReservationCreate(ContractModel):
    book_id: int = Field(gt=0)
    member_id: int = Field(gt=0)


class NotificationCreate(ContractModel):
    member_id: int = Field(gt=0)
    channel: Literal["email", "sms"]
    subject: str | None = Field(default=None, max_length=200)
    message: str = Field(min_length=1)


class EmailNotificationCreate(ContractModel):
    member_id: int = Field(gt=0)
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1)


class SmsNotificationCreate(ContractModel):
    member_id: int = Field(gt=0)
    message: str = Field(min_length=1)


class LoanFineCalculate(ContractModel):
    loan_id: int = Field(gt=0)


class FinePay(ContractModel):
    mpesa_receipt: str | None = Field(default=None, max_length=40)


class MpesaInitiate(ContractModel):
    fine_id: int = Field(gt=0)
    phone: str = Field(min_length=10, max_length=15)


class CategorizeRequest(ContractModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    publisher: str | None = None
    author_names: list[str] = Field(default_factory=list)


class ChatRequest(ContractModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = Field(default=None, max_length=100)


class MpesaReceiptBody(ContractModel):
    mpesa_receipt: str | None = None


class StudentVerifyResponse(ContractModel):
    reg_no: str
    enrolled: bool

# Response models keep the generated /openapi.json useful for contract review.
from datetime import date, datetime


class ErrorOut(ContractModel):
    code: str
    message: str


class HealthOut(ContractModel):
    status: str
    database: str


class LoginOut(ContractModel):
    token: str
    member_id: int
    role: Literal["member", "librarian"]


class PageMetaOut(ContractModel):
    page: int
    limit: int
    total: int


class BookOut(ContractModel):
    id: int
    isbn: str | None = None
    title: str
    description: str | None = None
    publisher: str | None = None
    published_year: int | None = None
    category_id: int | None = None
    author_ids: list[int] = Field(default_factory=list)
    total_copies: int = 1
    available_copies: int = 0


class BookListOut(ContractModel):
    data: list[BookOut]
    meta: PageMetaOut


class MemberOut(ContractModel):
    id: int
    reg_no: str
    full_name: str
    email: EmailStr
    phone: str | None = None
    member_type: Literal["student", "staff"] | None = None
    is_active: bool


class MemberListOut(ContractModel):
    data: list[MemberOut]
    meta: PageMetaOut


class LoanOut(ContractModel):
    id: int
    book_id: int
    member_id: int
    borrowed_at: datetime | None = None
    due_date: date
    returned_at: datetime | None = None
    renewal_count: int = 0
    status: Literal["active", "returned", "overdue"]


class LoanListOut(ContractModel):
    data: list[LoanOut]
    meta: PageMetaOut


class ReservationOut(ContractModel):
    id: int
    book_id: int
    member_id: int
    reserved_at: datetime | None = None
    expires_at: datetime | None = None
    status: Literal["waiting", "ready", "fulfilled", "cancelled"]


class ReservationListOut(ContractModel):
    data: list[ReservationOut]
    meta: PageMetaOut


class FineOut(ContractModel):
    id: int
    loan_id: int
    member_id: int
    amount: float
    reason: Literal["overdue", "damage"]
    status: Literal["unpaid", "paid"]
    issued_at: datetime | None = None
    paid_at: datetime | None = None
    mpesa_receipt: str | None = None


class FineListOut(ContractModel):
    data: list[FineOut]
    meta: PageMetaOut


class FineCalculationOut(ContractModel):
    loan_id: int
    days_overdue: int
    amount: float


class CategoryOut(ContractModel):
    id: int
    name: str
    description: str | None = None


class AuthorOut(ContractModel):
    id: int
    name: str
    bio: str | None = None


class AuthorListOut(ContractModel):
    data: list[AuthorOut]
    meta: PageMetaOut


class NotificationOut(ContractModel):
    id: int
    member_id: int
    channel: Literal["email", "sms"]
    subject: str | None = None
    message: str
    status: Literal["pending", "sent", "failed"]
    sent_at: datetime | None = None


class NotificationListOut(ContractModel):
    data: list[NotificationOut]
    meta: PageMetaOut


class MpesaInitiateOut(ContractModel):
    checkout_request_id: str


class DemandForecastOut(ContractModel):
    book_id: int
    forecast_period: date
    estimated_loans: float
    confidence: float = Field(ge=0, le=1)


class CategorySuggestionOut(ContractModel):
    category_id: int
    name: str | None = None
    confidence: float = Field(ge=0, le=1)


class CategorizeResponseOut(ContractModel):
    suggestions: list[CategorySuggestionOut]


class ChatResponseOut(ContractModel):
    message: str
    conversation_id: str | None = None
    sources: list[str] = Field(default_factory=list)
