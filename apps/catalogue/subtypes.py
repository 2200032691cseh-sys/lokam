CATALOGUE_SUBTYPES: dict[str, dict[str, str]] = {
    "history": {
        "period": "Historical period",
        "civilization": "Civilization",
        "kingdom": "Kingdom",
        "empire": "Empire",
        "figure": "Historical figure",
        "dynasty": "Dynasty",
        "event": "Historical event",
        "movement": "Political movement",
        "historical-place": "Historical place",
        "archaeological-site": "Archaeological site",
        "question": "Historical question",
    },
    "movie": {"documentary": "Documentary"},
    "culture": {
        "culture": "Culture",
        "region": "Cultural region",
        "community": "Community",
        "tradition": "Tradition",
        "custom": "Custom",
        "festival": "Festival",
        "heritage-site": "Heritage site",
        "expression": "Cultural expression",
        "craft": "Craft",
        "personal-heritage": "Personal heritage",
        "experience": "Cultural experience",
    },
    "tv-show": {"documentary": "Documentary"},
    "language": {
        "language": "Language",
        "writing-system": "Writing system",
        "script": "Script",
        "alphabet": "Alphabet",
        "linguistic-subject": "Linguistic subject",
    },
    "place": {
        "country": "Country",
        "region": "Region",
        "city": "City",
        "town": "Town",
        "landmark": "Landmark",
        "museum": "Museum",
        "historical-site": "Historical site",
        "archaeological-site": "Archaeological site",
        "natural-destination": "Natural destination",
        "restaurant": "Restaurant",
    },
}


def subtype_label(kind: str, subtype: str) -> str:
    return CATALOGUE_SUBTYPES.get(kind, {}).get(subtype, "")
