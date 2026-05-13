from __future__ import annotations

WATCHLISTS = [
    {
        "name": "MINI Cooper S / JCW 2.0",
        "queries": ["mini"],
        "brand": "MINI",
        "include_any": ["cooper s", "john cooper works", "jcw"],
        "engine_min_cc": 1950,
        "engine_max_cc": 2050,
        "registration_year_min": 2017,
        "mileage_max_km": 100000,
        "fuel_type_allow": ["Petrol"],
    },
    {
        "name": "BMW High-Power",
        "queries": [
            "bmw 328",
            "bmw 330",
            "bmw 340",
            "bmw m340",
            "bmw 430",
            "bmw 435",
            "bmw 440",
            "bmw m440",
            "bmw m135",
            "bmw m140",
            "bmw m235",
            "bmw m240",
        ],
        "brand": "BMW",
        "include_any": [
            "328i",
            "330i",
            "340i",
            "m340i",
            "430i",
            "435i",
            "440i",
            "m440i",
            "m135i",
            "m140i",
            "m235i",
            "m240i",
        ],
        "exclude_any": ["330ci", "330e", "plug-in hybrid", "mild hybrid"],
        "registration_year_min": 2017,
        "mileage_max_km": 120000,
        "fuel_type_allow": ["Petrol"],
    },
]

SPORTY_SEARCH_IDEAS = [
    "BMW 330i",
    "BMW 340i / M340i",
    "BMW 430i / 440i / M440i",
    "BMW M135i / M140i / M235i / M240i",
    "MINI Cooper S / JCW",
    "Volkswagen Golf GTI / Golf R",
    "Audi S3 / S4",
    "Mercedes-AMG A35 / A45 / CLA45 / C43",
    "Cupra Leon / Formentor",
]

DEFAULT_SCHEDULE = {
    "enabled": False,
    "interval_hours": 24,
    "last_run": None,
    "next_run": None,
}
