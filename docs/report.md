# ghumna_jum: Local Tourism Services Discovery and Travel Assistance Platform

Final-year Computer Engineering project report (draft).

**Pilot region:** Koshi Province, Nepal
**Stack:** HTML5, CSS3, Bootstrap 5, JavaScript, Jinja2, Python 3.12, FastAPI,
SQLAlchemy 2, Pydantic, PostgreSQL 16, Alembic, Pytest, Draw.io, Render

---

## Abstract

Nepal has many small tourism businesses: hotels, homestays, local transport
operators and guides. Many of them are hard to find online, and tourists often
depend on middlemen. This project, **ghumna_jum**, is a web platform where
tourists can find, contact and review local tourism providers, starting with
Koshi Province.

The system has three roles: tourist, service provider and administrator.
Tourists search and filter approved listings, send enquiries, save favourites
and write reviews. Providers manage a business profile and three kinds of
listings (accommodation, transport and tourism services) with photos, rooms and
routes. Administrators approve providers and listings, moderate reviews and
manage user accounts.

The platform is built with FastAPI, SQLAlchemy and PostgreSQL. It has 19
database tables, server-rendered pages with Jinja2 and Bootstrap 5, and a JSON
API under `/api/v1`. The project was built in small phases, and each phase was
checked with automated tests. The test suite has 40 tests and all of them pass
against the local PostgreSQL database. A Render Blueprint (`render.yaml`) and a
deployment guide are included for an online demo.

The project does not include a payment gateway, a booking engine, live GPS or
live availability. Demo data is clearly marked and uses fake contact details.

---

## 1. Introduction

### 1.1 Background

Tourism is an important part of Nepal's economy. Outside the big cities, most
tourism services are run by small local businesses. Information about them is
often spread over social media pages, phone numbers and word of mouth. A
traveller who wants a room in Ilam, a jeep to a trail head or a local guide has
no simple place to compare options and contact the provider directly.

### 1.2 Problem statement

1. Local providers have no simple, shared platform to show their services.
2. Tourists cannot easily compare prices, services and real customer feedback.
3. There is no easy way for a tourist to contact the provider directly without
   a middleman or a paid booking system.
4. A public platform needs a way to keep out false listings and abusive
   reviews.

### 1.3 Objectives

1. Build a web platform where tourists can search, filter and view local
   tourism services.
2. Let tourists contact providers directly through enquiries, save favourites
   and write reviews.
3. Let providers register, create a business profile and manage their listings
   with photos.
4. Let an administrator approve providers and listings, moderate reviews and
   manage user accounts.
5. Use only real data entered by users. Do not show fake ratings, fake
   availability or invented contact details.
6. Prepare the project for an online demo and for an academic viva.

### 1.4 Scope

**In scope**

- Three user roles: tourist, provider, administrator.
- Koshi Province pilot: geography tables for all seven provinces, 14 Koshi
  districts, municipalities, destinations and service categories.
- Three listing types: accommodation (including homestays), transport services
  with routes, and tourism services.
- Enquiries with provider replies, favourites, and reviews with ratings.
- Provider dashboard statistics, admin dashboard statistics, approvals and
  moderation.
- Public HTML pages and a JSON API.
- Automated tests, Draw.io diagrams, deployment files and documentation.

**Out of scope**

- Payment gateway and online booking.
- Live GPS tracking and live room or seat availability.
- Fake reviews, fake ratings or fake verification badges.
- Real business contact details presented as verified.
- A mobile app (the pages are responsive in a mobile browser).

### 1.5 Limitations

- Demo accounts and demo listings are for study and demonstration only.
- The free Render plan has no persistent disk, so uploaded photos are lost on
  redeploy. The guide explains how to add a disk.
- Uploaded photos are stored on the local disk, not in an object store.

---

## 2. Technology review

| Layer | Choice | Reason |
|---|---|---|
| Frontend | HTML5, CSS3, Bootstrap 5, JavaScript, Jinja2 | Simple server-rendered pages. Fast to build and easy to explain. No separate frontend build step |
| Backend | Python 3.12, FastAPI | Clear routing, automatic API docs at `/docs`, good validation |
| Validation | Pydantic | Shared checks for forms and JSON input |
| ORM | SQLAlchemy 2 | Readable models, relationships and queries |
| Database | PostgreSQL 16 | Strong constraints, partial unique indexes and check constraints |
| Migrations | Alembic | Every table change is a saved, repeatable script |
| Security | bcrypt, signed session cookie (Starlette SessionMiddleware) | Password hashing and a simple login session |
| Tests | Pytest with FastAPI TestClient | Tests run against the real database |
| Diagrams | Draw.io | Editable diagrams for the report and viva |
| Hosting | Render (Blueprint) | Free web service and PostgreSQL for a demo |

---

## 3. Methodology

The project uses an **incremental (step-by-step) development** approach. Each
phase produced working code, and each phase ended with tests and a live check.

| Phase | Work | Result |
|---|---|---|
| 1 | Planning: scope, roles, stack, rules | Approved plan |
| 2 | Foundation: app setup, config, database, health check, Alembic, README | App starts, health check OK |
| 3 | Database: 19 tables, one migration, seed script | Seed data loaded |
| 4 | Authentication: register, login, logout, roles | Session login works |
| 5 | Provider module: profile, 3 listing types, rooms, facilities, routes, photos | Provider can manage listings |
| 6 | Public discovery: home, list, detail, search, filters, pagination, API | Public pages and API work |
| 7a | Enquiries, favourites, reviews | Tourist forms and provider inbox |
| 7b | Dashboards and admin: statistics, approvals, moderation, users | Admin area works |
| 8 | Final polish: UI details, Render deployment files, diagrams, documentation | Ready for demo and viva |

Version control uses Git. Tests are run with `pytest` after each change.

---

## 4. System analysis and design

### 4.1 System architecture

See `docs/diagrams/01_system_architecture.drawio`.

- The **browser** sends HTTP requests to the FastAPI application.
- **Page routers** return HTML built with Jinja2 templates. **API routers**
  under `/api/v1` return JSON.
- **Dependencies** check the signed session cookie and the user role.
- The **service layer** holds the business rules: providers, listings, search,
  images, enquiries, favourites, reviews, dashboard and admin. Routers stay
  thin.
- **SQLAlchemy models** map 19 tables in **PostgreSQL**. Alembic manages the
  table changes.
- Static files (`/static`) and uploaded photos (`/uploads`) are served by the
  app.

### 4.2 Use cases

See `docs/diagrams/02_use_case.drawio`.

**Tourist:** register and log in; browse and search approved listings; view
details and contact details; send an enquiry; save and remove favourites;
write a rating and review.

**Service provider:** register and log in; create and edit the business
profile; add, edit and delete own listings with photos, rooms and routes; reply
to enquiries; see dashboard statistics.

**Administrator:** approve or reject provider profiles; approve or reject
listings with a note; hide or publish reviews; deactivate or activate users;
view platform statistics.

**Main rules**

- A provider needs an approved profile to add listings. Every new or edited
  listing starts as `pending`.
- Only approved listings appear on public pages and in the public API.
- Only tourists can send enquiries, save favourites and write reviews.
  Providers get `403`.
- A tourist can review each listing once (also blocked by a database unique
  index).
- An admin cannot deactivate their own account. A deactivated user cannot log
  in.
- Hidden reviews do not show publicly and do not count in ratings.

### 4.3 Data flow

See `docs/diagrams/03_dfd_level1.drawio`.

Processes: 1.0 accounts and session, 2.0 provider profile and listings, 3.0
search and view approved listings, 4.0 enquiries, favourites and reviews, 5.0
admin approvals, moderation and user management.

Data stores: D1 users, D2 providers, D3 listings, D4 activity (enquiries,
favourites, reviews), D5 reference data (geography and categories).

### 4.4 Database design

See `docs/diagrams/04_er_diagram.drawio`. The database has 19 tables.

| Group | Tables |
|---|---|
| Users and access | `users`, `user_profiles` |
| Providers | `service_providers`, `provider_approvals` |
| Reference data | `provinces`, `districts`, `municipalities`, `destinations`, `service_categories` |
| Accommodation | `accommodations`, `accommodation_rooms`, `accommodation_facilities` |
| Transport | `transport_services`, `transport_routes` |
| Tourism services | `tourism_services` |
| Photos | `service_images` |
| Tourist activity | `enquiries`, `favourites`, `reviews` |

**Design choices**

- One `service_providers` row per provider user. Listings belong to a provider.
- Every provider decision is saved in `provider_approvals` (provider, admin,
  action, remarks, time).
- Listings keep `status`, `admin_note`, `reviewed_by_id` and `reviewed_at`.
  The last admin decision stays with the listing.
- Enquiries, favourites and reviews each link to **exactly one** listing. They
  have three nullable foreign keys (accommodation, transport service, tourism
  service) and a `CHECK` constraint that exactly one is set.
- Fixed-choice columns (`role`, `approval_status`, `status`,
  `moderation_status`) are `VARCHAR` with `CHECK` constraints. This is simple
  to migrate and clear to read.
- `reviews` has a rating `CHECK` (1 to 5) and partial unique indexes that stop
  a tourist from reviewing the same listing twice.
- Deleting a user removes their provider profile, listings, enquiries, reviews
  and favourites through cascades.

### 4.5 Security design

- Passwords are stored as bcrypt hashes. Plain passwords are never saved.
- Login uses a signed session cookie (`itsdangerous`). The browser cannot read
  or change it without the secret key. The cookie is `SameSite=Lax` and
  `Secure` in production.
- Role checks live in one place (`app/dependencies/auth.py`): a guest gets
  `401` from the API and a login redirect from pages; a wrong role gets `403`.
- Ownership checks return `404` for another provider's listing or enquiry, so
  ids cannot be probed.
- Redirect targets pass through `safe_next_url`, which blocks open redirects.
- Photo uploads: maximum 6 per listing, JPG/PNG/WEBP only, maximum 5 MB,
  file signature check, random file names.
- Forms show short plain-English error messages.

---

## 5. Implementation

### 5.1 Authentication
Register, login and logout pages and API endpoints. Role choices at register
are tourist, provider and admin is blocked. A deactivated account gets `401` at
login.

### 5.2 Provider management
Provider profile form; create, edit and delete forms for accommodation (with
rooms and facilities), transport (with routes) and tourism services; photo
upload and delete. Editing a listing sends it back to `pending`.

### 5.3 Public discovery
Home page with featured destinations and listing sections; list pages for
accommodations, homestays, transport and tourism services; detail pages;
cross-type search. A shared search service gives the same results to pages and
the API: district, category, price range, minimum rating, sorting and
pagination.

### 5.4 Enquiries, favourites and reviews
Enquiry form and pages on tourist, provider and listing detail views; provider
reply with status; favourite toggle and list; review form with rating 1 to 5.
Average ratings come from published reviews only.

### 5.5 Dashboards and admin
- Provider dashboard: total, pending and approved listings; total and pending
  enquiries; average rating; five latest enquiries; listing tables with admin
  notes.
- Admin dashboard: counts, two bar charts (listings by type, top districts)
  and latest enquiries.
- Admin pages: providers, listings, reviews and users, each with filters and
  clear status messages.

### 5.6 Demo data
`scripts/seed.py` loads 7 provinces, 14 Koshi districts, 19 municipalities, 6
destinations, 26 categories, 6 demo users, 6 accommodations, 3 transport
services with 5 routes, and 4 tourism services. All demo names include
"(Demo)" and demo contact details are fake. Six demo accounts use password
`Demo@1234`.

---

## 6. Testing

### 6.1 Approach

- **Framework:** Pytest with FastAPI `TestClient`.
- **Database:** the real local PostgreSQL database, not mocks. Tests that
  create users remove them afterwards, and cascades remove related rows.
- **Checks:** HTTP status codes, redirects, database rows, page text and API
  JSON.
- **Live checks:** after each phase, the app was started locally and key pages
  were checked with HTTP requests.

### 6.2 Test files and coverage

| File | Tests | What is checked |
|---|---|---|
| `test_health.py` | 2 | Health endpoint and database connection; home page renders |
| `test_database.py` | 4 | Seed is safe to run twice; rating 1-5 check; one-listing check; no duplicate review |
| `test_auth.py` | 8 | Register, login, logout API; duplicate email; weak password; no admin sign-up; role dependency; register and login pages |
| `test_provider.py` | 6 | Profile API and roles; pending provider blocked; accommodation create/edit/photo upload/delete; transport and tourism forms; ownership 404 |
| `test_public.py` | 9 | Home page shows only approved listings; API filters; pending detail hidden; rating filter; list and detail pages; search page |
| `test_tourist.py` | 5 | Enquiry and reply; validation and permissions; reply ownership; favourites; reviews, duplicates and ratings |
| `test_admin.py` | 6 | Admin role checks and dashboard numbers; provider approval flow and history; listing approval, note required and public pages; review moderation and rating effect; user deactivate/activate; provider dashboard statistics |

**Result:** `40 passed` (1 Starlette deprecation warning about
`TemplateResponse`; no failure).

### 6.3 Sample test cases

| ID | Case | Expected | Status |
|---|---|---|---|
| T1 | Guest opens `/admin/` | 303 redirect to `/login?next=/admin/` | Pass |
| T2 | Tourist opens `/admin/` | 403 | Pass |
| T3 | Admin rejects a listing with an empty note | Redirect with `error=...`; listing stays `pending` | Pass |
| T4 | Admin rejects a listing with a note | Listing `rejected`, note saved; provider sees note; not public | Pass |
| T5 | Admin approves a listing | Status `approved`; detail page and API return 200 | Pass |
| T6 | Admin hides a review | Review not shown publicly; rating count becomes 0 | Pass |
| T7 | Admin deactivates a user | User cannot log in (401) | Pass |
| T8 | Admin tries to deactivate own account | Refused with error message | Pass |
| T9 | Pending provider adds a listing | Redirected, listing not created | Pass |
| T10 | Provider edits another provider's listing | 404 | Pass |
| T11 | Tourist sends an enquiry and provider replies | Reply saved; tourist sees it on `/my/enquiries` | Pass |
| T12 | Duplicate review by same tourist | Blocked | Pass |
| T13 | Upload a `.txt` file as a photo | Rejected; no file saved | Pass |
| T14 | Run seed twice | No duplicate geography rows | Pass |

### 6.4 What testing does not cover

- Visual layout and responsive behaviour were not checked in a real browser by
  the developer. The pages use standard Bootstrap 5 components.
- No load or security penetration test was done.
- The Render deployment was not run as part of this work.

---

## 7. Deployment

A Render Blueprint (`render.yaml`) and the guide `docs/deployment.md` are
included. The Blueprint creates one web service and one PostgreSQL database.

- Build: `pip install -r requirements.txt && alembic upgrade head`
- Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check: `/api/v1/health`
- Secrets (`SECRET_KEY`, `DATABASE_URL`) are environment variables. `.env` is
  not committed.
- After the first deploy, run `python -m scripts.seed` once in the Render Shell.
- Free plan limits: no persistent disk for photos, and the free database
  expires after about 30 days.

---

## 8. Conclusion and future work

### 8.1 Conclusion

ghumna_jum meets its objectives. Tourists can find and contact local tourism
providers in Koshi Province, save favourites and share real reviews. Providers
can present their services with photos, rooms and routes after admin approval.
Administrators can approve providers and listings, moderate reviews and manage
users. The system follows a clear layered design, keeps the business rules in
one place, and is covered by 40 automated tests that pass.

The project also keeps its limits clear: there is no booking or payment, no
fake data, and every demo record is marked "(Demo)".

### 8.2 Future work

1. Expand from Koshi Province to all provinces with local data.
2. Add a booking and payment gateway (for example eSewa or Khalti) if the
   business rules are ready.
3. Add live availability once providers can maintain it.
4. Move uploaded photos to cloud storage (for example Cloudinary or S3).
5. Add email or SMS notifications for new enquiries and replies.
6. Add password reset by email and email verification.
7. Add provider analytics over time (views and enquiries per month).

---

## References

1. FastAPI documentation - https://fastapi.tiangolo.com
2. SQLAlchemy 2 documentation - https://docs.sqlalchemy.org
3. PostgreSQL 16 documentation - https://www.postgresql.org/docs/16/
4. Bootstrap 5 documentation - https://getbootstrap.com/docs/5.3/
5. Jinja2 documentation - https://jinja.palletsprojects.com
6. Alembic documentation - https://alembic.sqlalchemy.org
7. Pytest documentation - https://docs.pytest.org
8. Render documentation - https://render.com/docs
9. OWASP Password Storage Cheat Sheet -
   https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html

## Appendix A: Project files of interest

| Path | Content |
|---|---|
| `docs/diagrams/` | Draw.io diagrams: architecture, use cases, DFD, ER |
| `docs/deployment.md` | Render deployment steps and notes |
| `docs/user_manual.md` | How to use the app as tourist, provider and admin |
| `README.md` | Setup, modules, rules and status |
| `tests/` | 40 automated tests |
| `render.yaml` | Render Blueprint |
