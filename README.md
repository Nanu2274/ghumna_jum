# ghumna_jum

Web platform that connects tourists with local tourism service providers in Nepal.
First pilot region: Koshi Province. The geographic tables cover all seven provinces.

## Tech stack

- Frontend: HTML5, CSS3, Bootstrap 5, JavaScript, Jinja2 templates
- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Pydantic
- Database: PostgreSQL 16, Alembic migrations
- Tests: Pytest

## Project structure

| Path | Purpose |
|---|---|
| `app/main.py` | FastAPI application, static files and router setup |
| `app/config.py` | Settings loaded from `.env` |
| `app/database.py` | Database engine, session factory and model base |
| `app/models/` | SQLAlchemy models (tables) |
| `app/schemas/` | Pydantic schemas for input validation and responses |
| `app/routers/pages/` | HTML page routes (Jinja2 templates) |
| `app/routers/api/` | JSON API routes under `/api/v1` |
| `app/services/` | Business logic used by the routers |
| `app/dependencies/` | Reusable dependencies: login check, role check |
| `app/utils/` | Small helpers such as password hashing and upload checks |
| `app/templates/` | Jinja2 HTML templates |
| `app/static/` | CSS, JavaScript and images |
| `migrations/` | Alembic migration scripts |
| `scripts/` | Seed data script |
| `tests/` | Pytest test files |
| `uploads/` | User-uploaded service images (not committed) |
| `docs/` | Report draft, user manual, deployment guide, Draw.io diagrams |
| `render.yaml` | Render Blueprint for the online demo |

## Local setup (macOS with Homebrew)

1. Install Python 3.12 and PostgreSQL 16:

   ```bash
   brew install python@3.12 postgresql@16
   brew services start postgresql@16
   ```

2. Create the database user and database:

   ```bash
   /opt/homebrew/opt/postgresql@16/bin/psql -d postgres -c \
     "CREATE ROLE ghumna WITH LOGIN PASSWORD 'ghumna_local_dev' CREATEDB;"
   /opt/homebrew/opt/postgresql@16/bin/psql -d postgres -c \
     "CREATE DATABASE ghumna_jum OWNER ghumna;"
   ```

3. Create the virtual environment and install packages:

   ```bash
   /opt/homebrew/opt/python@3.12/bin/python3.12 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and set `DATABASE_URL` and `SECRET_KEY`.
   Generate a secret key with `openssl rand -hex 32`.

5. Run the application:

   ```bash
   .venv/bin/python run.py
   ```

   Open http://127.0.0.1:8000 for the home page.
   Open http://127.0.0.1:8000/docs for the API documentation.
   Check the database connection at http://127.0.0.1:8000/api/v1/health.

6. Run tests:

   ```bash
   .venv/bin/python -m pytest
   ```

## Demo data

Seed reference data (7 provinces, 14 Koshi districts, categories, destinations)
and clearly labelled demo listings:

```bash
.venv/bin/python -m scripts.seed
```

The script is safe to run more than once. Demo names contain "(Demo)".
Demo contact details and prices are fake.

Demo accounts (all use password `Demo@1234`):

| Email | Role |
|---|---|
| admin@ghumna.test | Admin |
| tourist@ghumna.test | Tourist |
| provider.stay@ghumna.test | Provider (hotels and homestays) |
| provider.rides@ghumna.test | Provider (transportation) |
| provider.trails@ghumna.test | Provider (tourism services) |
| provider.pending@ghumna.test | Provider waiting for approval |

## Database migrations

```bash
# Apply all migrations
.venv/bin/alembic upgrade head

# Create a new migration after changing models
.venv/bin/alembic revision --autogenerate -m "describe change"
```

Never edit the database tables by hand. Always use migrations.

## Authentication

Sessions use a signed cookie. Passwords are stored as bcrypt hashes.

Pages: `/register`, `/login`, `POST /logout`.

API endpoints:

| Method | Path | Use |
|---|---|---|
| POST | `/api/v1/auth/register` | Create a tourist or provider account |
| POST | `/api/v1/auth/login` | Start a session |
| POST | `/api/v1/auth/logout` | End the session |
| GET | `/api/v1/auth/me` | Profile of the logged-in user (401 when not logged in) |

## Provider management

Provider pages (login as a provider first):

| Page | Use |
|---|---|
| `/provider/` | Business profile status and all own listings |
| `/provider/profile` | Create or update the business profile |
| `/provider/accommodations/new` | Add an accommodation listing |
| `/provider/transport/new` | Add a transport listing with routes |
| `/provider/tourism/new` | Add a tourism service listing |

API endpoints (provider role only):

| Method | Path | Use |
|---|---|---|
| GET | `/api/v1/provider/profile` | Get own business profile |
| POST | `/api/v1/provider/profile` | Create business profile (starts as pending) |
| PUT | `/api/v1/provider/profile` | Update business profile |

Rules:

- A new provider profile waits for admin approval.
- Listings can be added only after the profile is approved.
- New and edited listings go to `pending` until an admin approves them.
- A provider can edit or delete only their own listings. Other listings return 404.
- Images: JPG, PNG or WEBP only, up to 5 MB, max 6 per listing.
- Deleting a listing also deletes its image files.

## Public discovery

Pages (no login needed):

| Page | Use |
|---|---|
| `/` | Homepage: search, destinations, popular listings, categories |
| `/accommodations` | Accommodation search with filters and pages |
| `/homestays` | Local and community homestays only |
| `/transport` | Transport search by route district, type, seats, fare |
| `/tourism-services` | Guides, trekking guides, agencies, restaurants |
| `/search?q=...` | Search across all three types |
| `/accommodations/{id}`, `/transport/{id}`, `/tourism-services/{id}` | Detail pages |

Public API (only approved listings are returned):

| Method | Path | Use |
|---|---|---|
| GET | `/api/v1/accommodations` | Search accommodation |
| GET | `/api/v1/accommodations/{id}` | Accommodation details |
| GET | `/api/v1/transport` | Search transport |
| GET | `/api/v1/transport/{id}` | Transport details with routes |
| GET | `/api/v1/tourism-services` | Search tourism services |
| GET | `/api/v1/tourism-services/{id}` | Tourism service details |

Common query parameters: `q`, `page`, `per_page`, `sort`, `category_id`,
`district_id`, `max_price`. Accommodation also accepts `min_price`,
`min_rating`, repeated `facility`, `homestay_only`. Transport accepts
`origin_district_id`, `destination_district_id`, `min_capacity`, `provider`.

## Enquiries, favourites and reviews

Tourist pages (login as a tourist):

| Page | Use |
|---|---|
| Detail pages (`/accommodations/...`, `/transport/...`, `/tourism-services/...`) | Send enquiry, save to favourites, write a review |
| `/my/enquiries` | Sent enquiries and provider replies |
| `/my/favourites` | Saved listings |

Provider page: `/provider/enquiries` - inbox with status filter and reply form.

Rules:

- An enquiry needs a message of 10 to 1000 characters. The provider is taken from the listing.
- Enquiry status starts as pending. The provider replies and sets responded, accepted, rejected or closed.
- A provider can reply only to enquiries for their own listings (404 otherwise).
- A tourist can save a listing once, and can remove it again (toggle button).
- A tourist can review a listing only once (database unique index also blocks duplicates).
- Ratings are calculated from published reviews only.
- New reviews are published. An admin can hide or publish a review later.

## Admin and dashboards

Provider dashboard (`/provider/`): real statistics for the logged-in provider - total, pending and approved listings, total and pending enquiries, and the average rating from published reviews. It also lists the five latest customer enquiries.

Admin pages (role `admin` only; guests are sent to login, other roles get 403):

| Page | Use |
|---|---|
| `/admin/` | Platform statistics: users, providers, listings, enquiries, reviews, listings by type, accommodation by district, latest enquiries |
| `/admin/providers` | Approve or reject provider profiles, with optional remarks and history of decisions |
| `/admin/listings` | Approve or reject listings, filter by status and type. Rejection needs a note; the provider sees it on their dashboard |
| `/admin/reviews` | Hide or publish reviews. Hidden reviews do not show publicly and do not count in ratings |
| `/admin/users` | Search and filter users by role, deactivate or activate accounts |

Rules:

- Every provider and listing decision is saved in the audit tables (`provider_approvals`, and `reviewed_by_id` / `reviewed_at` / `admin_note` on listings).
- Approving a listing makes it public at once. Rejecting a listing requires a note of at most 500 characters.
- An admin cannot deactivate their own account. Deactivated users cannot log in (login returns 401).
- Each admin page shows its short status message through redirect query params (`done=1` or `error=...`), so refreshing does not repeat the action.
- Demo admin login: `admin@ghumna.test` / `Demo@1234`. Demo pending provider: "Ilam Homestay Network (Demo)". Demo pending listing: "Dhankuta Hill Guesthouse (Demo)".

## Status

- Phase 1: Planning - done.
- Phase 2: Foundation - FastAPI, PostgreSQL, SQLAlchemy, Alembic and health endpoint working.
- Phase 3: Database - 19 tables in the first migration, seed data loaded.
- Phase 4: Authentication - register, login, logout, session cookie, role checks.
- Phase 5: Provider management - profile, three listing types, routes, rooms, photos, ownership checks.
- Phase 6: Public discovery - homepage, list and detail pages, shared search, filters, pagination, public API.
- Phase 7a: Enquiries, favourites and reviews - tourist forms, provider inbox, ratings from real reviews.
- Phase 7b: Dashboards and admin - provider statistics, provider and listing approvals, review moderation, user management.
- Phase 8: Final polish - active nav links, favicon, demo accounts box on the login page, Render Blueprint and deployment guide, four Draw.io diagrams, report draft and user manual.

## Deployment (Render)

`render.yaml` defines a Python web service and a PostgreSQL database for the
online demo. The build runs the migrations, and the app starts with uvicorn.

1. Push the project to GitHub (do not commit `.env`).
2. In Render choose **New > Blueprint** and pick the repository.
3. After the first deploy, run `python -m scripts.seed` once in the Render Shell.

See `docs/deployment.md` for all steps, settings and free-plan limits (photos
are not kept without a disk, and the free database expires after about 30 days).

## Documentation and diagrams

| File | Content |
|---|---|
| `docs/report.md` | Project report draft: abstract, design, implementation, testing, conclusion |
| `docs/user_manual.md` | Steps for tourist, provider and admin, with the demo accounts |
| `docs/deployment.md` | Render deployment guide |
| `docs/diagrams/01_system_architecture.drawio` | System architecture |
| `docs/diagrams/02_use_case.drawio` | Use cases for the three roles |
| `docs/diagrams/03_dfd_level1.drawio` | Data flow diagram, level 1 |
| `docs/diagrams/04_er_diagram.drawio` | Entity relationship diagram, 19 tables |

Open the `.drawio` files with https://app.diagrams.net or the Draw.io desktop
app.

## Status

- Phase 1: Planning - done.