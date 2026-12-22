# Lecturer contract coverage matrix

This matrix tracks the HTTP operation surface against the canonical OpenAPI 3.0.3 contract. The FastAPI-generated OpenAPI document was checked for the same 32 path patterns and 44 method/path combinations. `pytest` asserts both the 44 unique operation IDs and the exact path/method set.

| Area | Method and path | operationId | Implementation |
|---|---|---|---|
| System | GET `/health` | `checkHealth` | Database connectivity check |
| Auth | POST `/auth/login` | `login` | Password verification and JWT issuance |
| Books | GET `/books` | `listBooks` | Search, category filter, pagination, sorting |
| Books | POST `/books` | `createBook` | Librarian create, ISBN uniqueness, author/category links |
| Books | GET `/books/{bookId}` | `getBook` | Retrieve one catalogue item |
| Books | PUT `/books/{bookId}` | `replaceBook` | Full replacement preserving borrowed-copy count |
| Books | PATCH `/books/{bookId}` | `updateBook` | Partial update with inventory validation |
| Books | DELETE `/books/{bookId}` | `deleteBook` | Delete unless a copy remains on loan |
| Members | GET `/members` | `listMembers` | Librarian member listing with pagination |
| Members | POST `/members` | `registerMember` | Public member registration |
| Members | GET `/members/{memberId}` | `getMember` | Self or librarian access |
| Members | PATCH `/members/{memberId}` | `updateMember` | Self or librarian profile update |
| Members | POST `/members/{memberId}/deactivate` | `deactivateMember` | Librarian deactivation |
| Loans | GET `/loans` | `listLoans` | Own loans for members; librarian filter/list |
| Loans | POST `/loans` | `borrowBook` | Eligibility, stock update, due date |
| Loans | GET `/loans/{loanId}` | `getLoan` | Own loan or librarian access |
| Loans | POST `/loans/{loanId}/return` | `returnLoan` | Close loan, restore stock, create overdue fine |
| Loans | POST `/loans/{loanId}/renew` | `renewLoan` | Renewal limit and reservation check |
| Reservations | GET `/reservations` | `listReservations` | Own reservations or librarian list |
| Reservations | POST `/reservations` | `createReservation` | Ready/waiting reservation state |
| Reservations | GET `/reservations/{reservationId}` | `getReservation` | Own reservation or librarian access |
| Reservations | DELETE `/reservations/{reservationId}` | `cancelReservation` | Cancel existing open reservation |
| Fines | GET `/fines` | `listFines` | Own fines or librarian list; status filter |
| Fines | GET `/fines/{fineId}` | `getFine` | Owner/librarian fine lookup |
| Fines | POST `/fines/calculate` | `calculateFine` | Calculate and upsert overdue fine |
| Fines | POST `/fines/{fineId}/pay` | `payFine` | Record payment and receipt reference |
| Categories | GET `/categories` | `listCategories` | Public category listing |
| Categories | POST `/categories` | `createCategory` | Authenticated create |
| Categories | GET `/categories/{categoryId}` | `getCategory` | Public category lookup |
| Authors | GET `/authors` | `listAuthors` | Public paginated author listing |
| Authors | POST `/authors` | `createAuthor` | Authenticated create |
| Authors | GET `/authors/{authorId}` | `getAuthor` | Public author lookup |
| Notifications | GET `/notifications` | `listNotifications` | Own notifications or librarian list |
| Notifications | POST `/notifications` | `sendNotification` | Queue email/SMS notification |
| External | GET `/external/isbn/{isbn}` | `lookupBookByIsbn` | Local catalogue then Open Library |
| External | GET `/external/students/verify` | `verifyStudentEnrollment` | Configurable registry or local adapter |
| External | POST `/payments/mpesa/initiate` | `initiateMpesaPayment` | Local mock checkout response |
| AI | GET `/ai/recommendations/{memberId}` | `getBookRecommendations` | History/category-based recommendations |
| AI | GET `/ai/search` | `searchBooks` | Token-based natural-language catalogue search |
| Notifications | POST `/notifications/email` | `sendEmailNotification` | Queue email record, HTTP 202 |
| Notifications | POST `/notifications/sms` | `sendSmsNotification` | Queue SMS record, HTTP 202 |
| AI | GET `/ai/forecast/demand` | `forecastBookDemand` | 90-day history extrapolation |
| AI | POST `/ai/categorize` | `suggestBookCategories` | Category relevance suggestions |
| AI | POST `/ai/chat` | `chatWithLibraryAssistant` | Retrieval-style catalogue support answer |

## Verification status

- **Verified:** 32 generated OpenAPI path patterns; 44 unique operation IDs; exact 44 HTTP method/path pairs; API health response; registration and login; role and record-ownership restrictions; category/author/book creation and book lookup; member borrowing and return; fine calculation and payment recording; standard error object shape.
- **Not live-verified:** MySQL deployment, Open Library network call, a real university student-registry service, Safaricom Daraja payment, outbound email/SMS delivery, and a third-party LLM. These require network access, provider credentials, or institutional endpoint details.
- **Policy assumptions:** 14-day loan period, two renewal limit, KES 10 daily fine. These are configurable in `.env` and must be confirmed with the lecturer/library before production use.
