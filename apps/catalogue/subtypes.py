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
    "tv-show": {"documentary": "Documentary"},
    "place": {"museum": "Museum"},
}


def subtype_label(kind: str, subtype: str) -> str:
    return CATALOGUE_SUBTYPES.get(kind, {}).get(subtype, "")
