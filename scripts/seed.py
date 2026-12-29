"""Seed reference data and demo data for ghumna_jum.

Run from the project folder:
    .venv/bin/python -m scripts.seed

The script is safe to run more than once. Existing rows are reused.

All demo businesses and listings have "(Demo)" in the name. Their contact
details, prices and addresses are fake and are only for demonstration.
"""

from datetime import time
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import (
    Accommodation,
    AccommodationFacility,
    AccommodationRoom,
    Destination,
    District,
    Municipality,
    ProviderApproval,
    Province,
    ServiceCategory,
    ServiceProvider,
    TourismService,
    TransportRoute,
    TransportService,
    User,
    UserProfile,
)
from app.utils.security import hash_password

DEMO_PASSWORD = "Demo@1234"

PROVINCES = [
    "Koshi",
    "Madhesh",
    "Bagmati",
    "Gandaki",
    "Lumbini",
    "Karnali",
    "Sudurpashchim",
]

KOSHI_DISTRICTS = [
    "Bhojpur",
    "Dhankuta",
    "Ilam",
    "Jhapa",
    "Khotang",
    "Morang",
    "Okhaldhunga",
    "Panchthar",
    "Sankhuwasabha",
    "Solukhumbu",
    "Sunsari",
    "Taplejung",
    "Terhathum",
    "Udayapur",
]

# A small set of real municipalities of Koshi Province, used by demo listings.
# More municipalities can be added later from the admin dashboard.
KOSHI_MUNICIPALITIES = {
    "Bhojpur": [("Bhojpur", "Municipality")],
    "Dhankuta": [("Dhankuta", "Municipality")],
    "Ilam": [("Ilam", "Municipality")],
    "Jhapa": [
        ("Birtamod", "Municipality"),
        ("Damak", "Municipality"),
        ("Mechinagar", "Municipality"),
    ],
    "Khotang": [("Diktel Rupakot Majhuwagadhi", "Municipality")],
    "Morang": [
        ("Biratnagar", "Metropolitan City"),
        ("Belbari", "Municipality"),
    ],
    "Okhaldhunga": [("Siddhicharan", "Municipality")],
    "Panchthar": [("Phidim", "Municipality")],
    "Sankhuwasabha": [("Khandbari", "Municipality")],
    "Solukhumbu": [("Solududhkunda", "Municipality")],
    "Sunsari": [
        ("Dharan", "Sub-Metropolitan City"),
        ("Itahari", "Sub-Metropolitan City"),
        ("Inaruwa", "Municipality"),
    ],
    "Taplejung": [("Phungling", "Municipality")],
    "Terhathum": [("Myanglung", "Municipality")],
    "Udayapur": [("Triyuga", "Municipality")],
}

# (group name, group slug, group key, [child category names])
CATEGORY_TREE = [
    (
        "Accommodation",
        "accommodation",
        "accommodation",
        [
            "Five-star hotel",
            "Four-star hotel",
            "Three-star hotel",
            "Other hotel",
            "Budget hotel",
            "Resort",
            "Boutique hotel",
            "Local homestay",
            "Community homestay",
            "Guesthouse",
        ],
    ),
    (
        "Transportation",
        "transportation",
        "transport",
        [
            "Local bus",
            "Tourist bus",
            "Private taxi",
            "Jeep",
            "Car rental",
            "Motorbike rental",
            "Airport pickup and drop-off",
            "Private tourist vehicle",
            "Group transportation",
        ],
    ),
    (
        "Tourism services",
        "tourism-services",
        "tourism",
        [
            "Tour guide",
            "Trekking guide",
            "Travel agency",
            "Restaurant",
        ],
    ),
]

# (district, name, slug, description, is_featured)
DESTINATIONS = [
    (
        "Ilam",
        "Ilam Tea Gardens",
        "ilam-tea-gardens",
        "Green tea hills in Ilam district, known for tea gardens and cool weather.",
        True,
    ),
    (
        "Taplejung",
        "Pathibhara Devi Temple",
        "pathibhara-devi-temple",
        "Hilltop temple in Taplejung district, visited by pilgrims and trekkers.",
        True,
    ),
    (
        "Taplejung",
        "Kanchenjunga Conservation Area",
        "kanchenjunga-conservation-area",
        "Protected mountain area around Mount Kanchenjunga in north-east Nepal.",
        True,
    ),
    (
        "Sunsari",
        "Koshi Tappu Wildlife Reserve",
        "koshi-tappu-wildlife-reserve",
        "Wetland reserve in Sunsari district, known for birds and wild water buffalo.",
        True,
    ),
    (
        "Khotang",
        "Halesi Mahadev Temple",
        "halesi-mahadev-temple",
        "Cave temple in Khotang district, a pilgrimage site for Hindu and Buddhist visitors.",
        False,
    ),
    (
        "Dhankuta",
        "Bhedetar",
        "bhedetar",
        "Hill viewpoint near Dhankuta on the way to the eastern hills.",
        False,
    ),
]


def slugify(text: str) -> str:
    """Turn a name like 'Local homestay' into 'local-homestay'."""
    return "-".join(text.lower().replace("&", "and").split())


def get_or_create(db: Session, model, lookup: dict, **values):
    """Return an existing row that matches lookup, or create a new one."""
    obj = db.scalar(select(model).filter_by(**lookup))
    if obj is not None:
        return obj
    obj = model(**lookup, **values)
    db.add(obj)
    db.flush()
    return obj


def seed_geography(db: Session) -> None:
    for name in PROVINCES:
        get_or_create(db, Province, {"name": name})

    koshi = db.scalar(select(Province).where(Province.name == "Koshi"))
    districts: dict[str, District] = {}
    for name in KOSHI_DISTRICTS:
        districts[name] = get_or_create(
            db, District, {"province_id": koshi.id, "name": name}
        )

    for district_name, municipalities in KOSHI_MUNICIPALITIES.items():
        district = districts[district_name]
        for name, muni_type in municipalities:
            get_or_create(
                db,
                Municipality,
                {"district_id": district.id, "name": name},
                type=muni_type,
            )


def seed_categories(db: Session) -> None:
    for sort_index, (name, slug, group, children) in enumerate(CATEGORY_TREE):
        parent = get_or_create(
            db,
            ServiceCategory,
            {"slug": slug},
            name=name,
            group_name=group,
            sort_order=sort_index,
        )
        for child_index, child_name in enumerate(children):
            get_or_create(
                db,
                ServiceCategory,
                {"slug": slugify(child_name)},
                name=child_name,
                group_name=group,
                parent_id=parent.id,
                sort_order=child_index,
            )


def seed_destinations(db: Session) -> None:
    for district_name, name, slug, description, is_featured in DESTINATIONS:
        district = db.scalar(select(District).where(District.name == district_name))
        get_or_create(
            db,
            Destination,
            {"slug": slug},
            district_id=district.id,
            name=name,
            description=description,
            is_featured=is_featured,
        )


def get_category(db: Session, slug: str) -> ServiceCategory:
    return db.scalar(select(ServiceCategory).where(ServiceCategory.slug == slug))


def get_district(db: Session, name: str) -> District:
    return db.scalar(select(District).where(District.name == name))


def get_municipality(db: Session, district: District, name: str) -> Municipality:
    return db.scalar(
        select(Municipality).where(
            Municipality.district_id == district.id, Municipality.name == name
        )
    )


def get_destination(db: Session, slug: str) -> Destination | None:
    return db.scalar(select(Destination).where(Destination.slug == slug))


def seed_users_and_providers(db: Session) -> dict[str, ServiceProvider]:
    """Create demo accounts and provider profiles.

    Admin password and tourist password are the same demo password.
    """
    password_hash = hash_password(DEMO_PASSWORD)

    admin = get_or_create(
        db,
        User,
        {"email": "admin@ghumna.test"},
        full_name="Admin (Demo)",
        password_hash=password_hash,
        role="admin",
    )

    tourist = get_or_create(
        db,
        User,
        {"email": "tourist@ghumna.test"},
        full_name="Demo Tourist",
        password_hash=password_hash,
        role="tourist",
    )
    get_or_create(
        db,
        UserProfile,
        {"user_id": tourist.id},
        phone="+977-00-0000000",
        address="Demo address, Biratnagar",
    )

    koshi = db.scalar(select(Province).where(Province.name == "Koshi"))
    accommodation_group = get_category(db, "accommodation")
    transport_group = get_category(db, "transportation")
    tourism_group = get_category(db, "tourism-services")

    provider_specs = [
        {
            "key": "stay",
            "email": "provider.stay@ghumna.test",
            "business_name": "Koshi Stay Group (Demo)",
            "category": accommodation_group,
            "district": "Morang",
            "municipality": "Biratnagar",
            "approval_status": "approved",
        },
        {
            "key": "rides",
            "email": "provider.rides@ghumna.test",
            "business_name": "Koshi Rides (Demo)",
            "category": transport_group,
            "district": "Sunsari",
            "municipality": "Dharan",
            "approval_status": "approved",
        },
        {
            "key": "trails",
            "email": "provider.trails@ghumna.test",
            "business_name": "Koshi Trails (Demo)",
            "category": tourism_group,
            "district": "Dhankuta",
            "municipality": "Dhankuta",
            "approval_status": "approved",
        },
        {
            # Waiting for admin approval, to show the approval workflow.
            "key": "pending",
            "email": "provider.pending@ghumna.test",
            "business_name": "Ilam Homestay Network (Demo)",
            "category": accommodation_group,
            "district": "Ilam",
            "municipality": "Ilam",
            "approval_status": "pending",
        },
    ]

    providers: dict[str, ServiceProvider] = {}
    for spec in provider_specs:
        user = get_or_create(
            db,
            User,
            {"email": spec["email"]},
            full_name=spec["business_name"],
            password_hash=password_hash,
            role="provider",
        )
        district = get_district(db, spec["district"])
        municipality = get_municipality(db, district, spec["municipality"])
        provider = get_or_create(
            db,
            ServiceProvider,
            {"user_id": user.id},
            business_name=spec["business_name"],
            category_id=spec["category"].id,
            description="Demo provider profile. Contact details are fake.",
            contact_email=spec["email"],
            contact_phone="+977-00-0000000",
            address=f"Demo address, {spec['municipality']}, {spec['district']}",
            province_id=koshi.id,
            district_id=district.id,
            municipality_id=municipality.id,
            approval_status=spec["approval_status"],
            approved_at=func.now() if spec["approval_status"] == "approved" else None,
        )
        providers[spec["key"]] = provider

        if spec["approval_status"] == "approved":
            has_approval = db.scalar(
                select(ProviderApproval).where(
                    ProviderApproval.provider_id == provider.id
                )
            )
            if has_approval is None:
                db.add(
                    ProviderApproval(
                        provider_id=provider.id,
                        admin_id=admin.id,
                        action="approved",
                        remarks="Demo seed approval.",
                    )
                )
    db.flush()
    return providers


def seed_accommodations(db: Session, provider: ServiceProvider) -> None:
    specs = [
        {
            "name": "Koshi Riverside Hotel (Demo)",
            "category": "three-star-hotel",
            "district": "Morang",
            "municipality": "Biratnagar",
            "destination": None,
            "price_min": Decimal("3500.00"),
            "price_max": Decimal("6500.00"),
            "description": (
                "Demo hotel listing in Biratnagar. Rooms, prices and facilities "
                "are examples for the project demonstration."
            ),
            "availability_note": "Demo note: rooms available on most dates. Confirm by enquiry.",
            "status": "approved",
            "is_featured": True,
            "rooms": [
                ("Standard Room", 2, Decimal("3500.00")),
                ("Deluxe Room", 2, Decimal("5500.00")),
                ("Family Room", 4, Decimal("6500.00")),
            ],
            "facilities": ["Wi-Fi", "Hot water", "Parking", "Restaurant", "Air conditioning"],
        },
        {
            "name": "Ilam Tea Garden Resort (Demo)",
            "category": "resort",
            "district": "Ilam",
            "municipality": "Ilam",
            "destination": "ilam-tea-gardens",
            "price_min": Decimal("4500.00"),
            "price_max": Decimal("9000.00"),
            "description": (
                "Demo resort listing near the tea hills of Ilam. Prices are examples only."
            ),
            "availability_note": "Demo note: open all year. More rooms free in winter.",
            "status": "approved",
            "is_featured": True,
            "rooms": [
                ("Deluxe Room", 2, Decimal("4500.00")),
                ("Tea View Cottage", 2, Decimal("6500.00")),
                ("Family Cottage", 4, Decimal("9000.00")),
            ],
            "facilities": ["Wi-Fi", "Hot water", "Restaurant", "Parking", "Garden"],
        },
        {
            "name": "Dharan Budget Stay (Demo)",
            "category": "budget-hotel",
            "district": "Sunsari",
            "municipality": "Dharan",
            "destination": None,
            "price_min": Decimal("1500.00"),
            "price_max": Decimal("2500.00"),
            "description": "Demo budget hotel listing in Dharan with simple rooms.",
            "availability_note": "Demo note: walk-ins accepted when rooms are free.",
            "status": "approved",
            "is_featured": False,
            "rooms": [
                ("Single Room", 1, Decimal("1500.00")),
                ("Double Room", 2, Decimal("2500.00")),
            ],
            "facilities": ["Wi-Fi", "Hot water", "Parking"],
        },
        {
            "name": "Dhankuta Hill Guesthouse (Demo)",
            "category": "guesthouse",
            "district": "Dhankuta",
            "municipality": "Dhankuta",
            "destination": "bhedetar",
            "price_min": Decimal("1800.00"),
            "price_max": Decimal("3000.00"),
            "description": (
                "Demo guesthouse listing waiting for admin approval. "
                "It is not visible on public pages yet."
            ),
            "availability_note": None,
            "status": "pending",
            "is_featured": False,
            "rooms": [("Double Room", 2, Decimal("1800.00"))],
            "facilities": ["Hot water", "Parking"],
        },
        {
            "name": "Solukhumbu Village Homestay (Demo)",
            "category": "local-homestay",
            "district": "Solukhumbu",
            "municipality": "Solududhkunda",
            "destination": None,
            "price_min": Decimal("1200.00"),
            "price_max": Decimal("2000.00"),
            "description": (
                "Demo local homestay listing. Stay with a local family and learn "
                "about village life in Solukhumbu."
            ),
            "availability_note": "Demo note: one family room with two beds. Book by enquiry.",
            "status": "approved",
            "is_featured": True,
            "host_name": "Demo Sherpa Family",
            "room_capacity": 4,
            "meals_available": "Dal bhat dinner and breakfast included (demo).",
            "cultural_activities": "Village walk and local cooking session (demo).",
            "rooms": [("Family Room", 2, Decimal("1500.00"))],
            "facilities": ["Home-cooked meals", "Hot water", "Shared bathroom"],
        },
        {
            "name": "Panchthar Community Homestay (Demo)",
            "category": "community-homestay",
            "district": "Panchthar",
            "municipality": "Phidim",
            "destination": None,
            "price_min": Decimal("1000.00"),
            "price_max": Decimal("1800.00"),
            "description": (
                "Demo community homestay listing run by a local group in Panchthar."
            ),
            "availability_note": "Demo note: 12 beds across six homes. Enquire in advance.",
            "status": "approved",
            "is_featured": False,
            "host_name": "Phidim Community Group (Demo)",
            "room_capacity": 12,
            "meals_available": "Local meals available on request (demo).",
            "cultural_activities": "Folk dance and local craft demonstration (demo).",
            "rooms": [("Shared Room", 2, Decimal("1000.00"))],
            "facilities": ["Home-cooked meals", "Shared bathroom"],
        },
    ]

    for spec in specs:
        category = get_category(db, spec["category"])
        district = get_district(db, spec["district"])
        municipality = get_municipality(db, district, spec["municipality"])
        destination = (
            get_destination(db, spec["destination"]) if spec["destination"] else None
        )

        accommodation = db.scalar(
            select(Accommodation).where(
                Accommodation.provider_id == provider.id,
                Accommodation.name == spec["name"],
            )
        )
        if accommodation is None:
            accommodation = Accommodation(
                provider_id=provider.id,
                name=spec["name"],
                description=spec["description"],
                address=f"Demo address, {spec['municipality']}, {spec['district']}",
                category_id=category.id,
                district_id=district.id,
                municipality_id=municipality.id,
                destination_id=destination.id if destination else None,
                price_min=spec["price_min"],
                price_max=spec["price_max"],
                availability_note=spec["availability_note"],
                host_name=spec.get("host_name"),
                room_capacity=spec.get("room_capacity"),
                meals_available=spec.get("meals_available"),
                cultural_activities=spec.get("cultural_activities"),
                status=spec["status"],
                is_featured=spec["is_featured"],
            )
            db.add(accommodation)
            db.flush()

        for room_type, capacity, price in spec["rooms"]:
            get_or_create(
                db,
                AccommodationRoom,
                {"accommodation_id": accommodation.id, "room_type": room_type},
                capacity=capacity,
                price_per_night=price,
            )
        for facility in spec["facilities"]:
            get_or_create(
                db,
                AccommodationFacility,
                {"accommodation_id": accommodation.id, "name": facility},
            )


def seed_transport(db: Session, provider: ServiceProvider) -> None:
    specs = [
        {
            "title": "Koshi Tourist Bus (Demo)",
            "category": "tourist-bus",
            "vehicle_type": "Medium tourist coach (demo)",
            "capacity": 35,
            "price_min": Decimal("500.00"),
            "price_max": Decimal("800.00"),
            "price_note": "per seat (demo price)",
            "service_area": "Biratnagar, Dharan and Birtamod",
            "description": "Demo tourist bus service along the east-west highway in Koshi Province.",
            "availability_note": "Demo note: one morning departure daily. Confirm seats by enquiry.",
            "status": "approved",
            "is_featured": True,
            "routes": [
                ("Biratnagar", "Morang", "Dharan", "Sunsari", time(7, 0), Decimal("500.00"), Decimal("1.50")),
                ("Biratnagar", "Morang", "Birtamod", "Jhapa", time(7, 0), Decimal("800.00"), Decimal("3.50")),
            ],
        },
        {
            "title": "Himalayan Jeep Service (Demo)",
            "category": "jeep",
            "vehicle_type": "Mahindra Scorpio Jeep (demo)",
            "capacity": 7,
            "price_min": Decimal("6000.00"),
            "price_max": Decimal("9000.00"),
            "price_note": "per trip (demo price)",
            "service_area": "Sunsari and Sankhuwasabha districts",
            "description": "Demo jeep service for hilly routes in eastern Nepal.",
            "availability_note": "Demo note: runs on request. Weather can change plans.",
            "status": "approved",
            "is_featured": False,
            "routes": [
                ("Dharan", "Sunsari", "Khandbari", "Sankhuwasabha", time(6, 30), Decimal("9000.00"), Decimal("7.00")),
            ],
        },
        {
            "title": "Koshi Airport Taxi (Demo)",
            "category": "airport-pickup-and-drop-off",
            "vehicle_type": "Sedan (demo)",
            "capacity": 4,
            "price_min": Decimal("1500.00"),
            "price_max": Decimal("2500.00"),
            "price_note": "per trip (demo price)",
            "service_area": "Biratnagar Airport, Itahari and Dharan",
            "description": "Demo airport pickup and drop-off service from Biratnagar Airport.",
            "availability_note": "Demo note: on call. Share your flight time in the enquiry.",
            "status": "approved",
            "is_featured": True,
            "routes": [
                ("Biratnagar Airport", "Morang", "Itahari", "Sunsari", None, Decimal("1500.00"), Decimal("1.00")),
                ("Biratnagar Airport", "Morang", "Dharan", "Sunsari", None, Decimal("2500.00"), Decimal("1.50")),
            ],
        },
    ]

    for spec in specs:
        category = get_category(db, spec["category"])
        service = db.scalar(
            select(TransportService).where(
                TransportService.provider_id == provider.id,
                TransportService.title == spec["title"],
            )
        )
        if service is None:
            service = TransportService(
                provider_id=provider.id,
                category_id=category.id,
                title=spec["title"],
                description=spec["description"],
                vehicle_type=spec["vehicle_type"],
                capacity=spec["capacity"],
                price_min=spec["price_min"],
                price_max=spec["price_max"],
                price_note=spec["price_note"],
                service_area=spec["service_area"],
                availability_note=spec["availability_note"],
                status=spec["status"],
                is_featured=spec["is_featured"],
            )
            db.add(service)
            db.flush()

        for (
            origin_name,
            origin_district,
            destination_name,
            destination_district,
            departure_time,
            fare,
            duration,
        ) in spec["routes"]:
            origin = get_district(db, origin_district)
            destination = get_district(db, destination_district)
            get_or_create(
                db,
                TransportRoute,
                {
                    "transport_service_id": service.id,
                    "origin_name": origin_name,
                    "destination_name": destination_name,
                },
                origin_district_id=origin.id,
                destination_district_id=destination.id,
                departure_time=departure_time,
                estimated_fare=fare,
                duration_hours=duration,
            )


def seed_tourism_services(db: Session, provider: ServiceProvider) -> None:
    specs = [
        {
            "name": "Dhankuta City Walk Guide (Demo)",
            "category": "tour-guide",
            "description": "Demo local tour guide service for Dhankuta town and Bhedetar.",
            "price": Decimal("2500.00"),
            "price_unit": "per day (demo price)",
            "service_area": "Dhankuta and Bhedetar",
            "status": "approved",
            "is_featured": False,
        },
        {
            "name": "Ilam Tea Trail Trekking Guide (Demo)",
            "category": "trekking-guide",
            "description": "Demo trekking guide service for day walks in the Ilam tea hills.",
            "price": Decimal("3500.00"),
            "price_unit": "per day (demo price)",
            "service_area": "Ilam and Panchthar",
            "status": "approved",
            "is_featured": True,
        },
        {
            "name": "Himalayan Trails Travel (Demo)",
            "category": "travel-agency",
            "description": "Demo travel agency for trip planning in Koshi Province.",
            "price": None,
            "price_unit": None,
            "service_area": "Koshi Province",
            "status": "approved",
            "is_featured": False,
        },
        {
            "name": "Koshi Kitchen Restaurant (Demo)",
            "category": "restaurant",
            "description": "Demo restaurant listing serving local food.",
            "price": Decimal("300.00"),
            "price_unit": "average meal price per person (demo price)",
            "service_area": "Biratnagar",
            "status": "approved",
            "is_featured": False,
        },
    ]

    for spec in specs:
        category = get_category(db, spec["category"])
        get_or_create(
            db,
            TourismService,
            {"provider_id": provider.id, "name": spec["name"]},
            category_id=category.id,
            description=spec["description"],
            price=spec["price"],
            price_unit=spec["price_unit"],
            service_area=spec["service_area"],
            status=spec["status"],
            is_featured=spec["is_featured"],
        )


def print_summary(db: Session) -> None:
    """Print row counts so the user can see that the seed worked."""
    models = [
        ("provinces", Province),
        ("districts", District),
        ("municipalities", Municipality),
        ("destinations", Destination),
        ("service_categories", ServiceCategory),
        ("users", User),
        ("service_providers", ServiceProvider),
        ("accommodations", Accommodation),
        ("transport_services", TransportService),
        ("transport_routes", TransportRoute),
        ("tourism_services", TourismService),
    ]
    print("Seed complete. Row counts:")
    for label, model in models:
        count = db.scalar(select(func.count()).select_from(model))
        print(f"  {label}: {count}")


def run_seed() -> None:
    db = SessionLocal()
    try:
        seed_geography(db)
        seed_categories(db)
        seed_destinations(db)
        providers = seed_users_and_providers(db)
        seed_accommodations(db, providers["stay"])
        seed_transport(db, providers["rides"])
        seed_tourism_services(db, providers["trails"])
        db.commit()
        print_summary(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
