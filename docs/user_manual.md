# User manual

ghumna_jum helps tourists find and contact local tourism service providers in
Nepal. The pilot region is Koshi Province. The app has three roles: tourist,
provider and administrator.

Start the app locally with `.venv/bin/python run.py` and open
http://127.0.0.1:8000. Load demo data first with `.venv/bin/python -m scripts.seed`.

All demo accounts use the password `Demo@1234`:

| Account | Role | Use |
|---|---|---|
| `tourist@ghumna.test` | Tourist | Search, enquire, save favourites, review |
| `provider.stay@ghumna.test` | Provider (approved) | Manage hotels and homestays |
| `provider.rides@ghumna.test` | Provider (approved) | Manage transport services |
| `provider.trails@ghumna.test` | Provider (approved) | Manage tourism services |
| `provider.pending@ghumna.test` | Provider (pending) | Waiting for admin approval |
| `admin@ghumna.test` | Admin | Approve, moderate and manage users |

The login page also shows the main demo accounts.

## 1. Tourist

1. **Find services.** Use the home page search box, the top menu
   (Accommodation, Homestays, Transport, Tourism services), or the search page.
   Filters cover district, category, price range and minimum rating.
2. **Read the details.** Each listing shows description, prices, photos,
   facilities or routes, contact details and published reviews. Only approved
   listings are public.
3. **Send an enquiry.** On a listing page, fill the enquiry form with a message
   and, if you like, a date and group size. You can do this only after you log
   in as a tourist. The provider replies on the listing's enquiry.
4. **Check replies.** Open **My enquiries** to see your messages, the status
   and the provider's reply.
5. **Save favourites.** Press the favourite button on a listing to save it.
   Press it again to remove it. Saved listings are under **Favourites**.
6. **Write a review.** After you log in, give a rating from 1 to 5 and a short
   comment. You can review each listing once. The average rating uses
   published reviews only.

Contact the provider directly before you travel. The app does not take
bookings or payments.

## 2. Service provider

1. **Register.** Choose the provider role on the register page. A provider
   must create a business profile first.
2. **Business profile.** Under **Provider dashboard > Business profile**, enter
   the business name, category, contact details and location. The profile
   starts as **pending**. It needs admin approval.
3. **Wait for approval.** When the profile is approved, you can add listings.
   If it is rejected, the page shows the admin remarks. Edit the profile and
   save it again to send it back for review.
4. **Add listings.** Choose Accommodation, Transport or Tourism service:
   - Accommodation: rooms (type, capacity, price per night), facilities and
     photos. Homestays use the same form with host fields.
   - Transport: vehicle details, price range and routes (origin, destination,
     time, fare, duration).
   - Tourism service: price, price unit and service area.
   - Photos: up to 6 per listing, JPG, PNG or WEBP, maximum 5 MB each.
5. **Approval of listings.** A new or edited listing starts as **pending**. If
   the admin rejects it, the dashboard shows the admin note. Edit and save the
   listing to send it back for review.
6. **Dashboard.** The dashboard shows your statistics: total, pending and
   approved listings, total and pending enquiries, average rating and the five
   latest customer enquiries.
7. **Enquiries.** Open **Enquiries** to read messages, write a reply and set the
   status (responded, accepted, rejected or closed).

You can edit or delete only your own listings. Another provider's listing shows
"not found".

## 3. Administrator

Log in as the admin to see the **Admin** menu.

1. **Dashboard (`/admin/`).** Shows counts for users, providers, listings,
   enquiries and reviews. It also shows listings by type and accommodation by
   district, with the latest enquiries.
2. **Providers (`/admin/providers`).** Filter by status. Approve a pending
   profile, or reject it with remarks. You can revoke an approval later. Every
   decision is saved in the approval history.
3. **Listings (`/admin/listings`).** Filter by status and type. Approve a
   listing to make it public at once. Reject it with a note for the provider
   (the note is required). Approving again clears the old note.
4. **Reviews (`/admin/reviews`).** Hide a bad review or publish a hidden one.
   Hidden reviews do not show on public pages and do not count in ratings.
5. **Users (`/admin/users`).** Search by name or email, filter by role, and
   deactivate or activate an account. A deactivated user cannot log in. You
   cannot deactivate your own account.

## Rules and limits

- No payment gateway and no booking engine. Tourists contact providers
  directly.
- No live GPS, live availability or invented ratings.
- Ratings come from real reviews stored in the database.
- Seed data uses "(Demo)" in names and fake contact details. It is for study
  and demonstration only.
- Guests are sent to the login page when they open a protected page. A wrong
  role gets "403 Forbidden".
