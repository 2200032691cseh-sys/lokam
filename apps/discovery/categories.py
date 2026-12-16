from apps.catalogue.models import ItemKind

SCREEN = {ItemKind.MOVIE, ItemKind.SHOW}
MUSIC = {
    ItemKind.MUSIC_ARTIST,
    ItemKind.MUSIC_ALBUM,
    ItemKind.MUSIC_RELEASE,
    ItemKind.MUSIC_RECORDING,
    ItemKind.MUSICAL_WORK,
}
CATEGORIES = {
    "books": ("Books", {ItemKind.BOOK, ItemKind.BOOK_EDITION}, None),
    "movies": ("Movies", {ItemKind.MOVIE}, None),
    "television": (
        "TV shows",
        {ItemKind.SHOW, ItemKind.SEASON, ItemKind.EPISODE},
        None,
    ),
    "music": ("Music", MUSIC, None),
    "documentaries": ("Documentaries", SCREEN, {"documentary"}),
    "videos": ("Educational videos", {ItemKind.LEARNING}, {"video"}),
    "podcasts": ("Podcasts", {ItemKind.LEARNING}, {"podcast"}),
    "history": ("Historical subjects", {ItemKind.HISTORY}, None),
    "culture": ("Cultures", {ItemKind.CULTURE}, None),
    "places": ("Destinations", {ItemKind.PLACE}, None),
    "cuisine": ("Cuisine", {ItemKind.CUISINE, ItemKind.DISH, ItemKind.PLACE}, None),
    "languages": ("Languages", {ItemKind.LANGUAGE}, None),
    "mythology": ("Mythology", {ItemKind.MYTHOLOGY}, None),
    "philosophy": (
        "Philosophy",
        {ItemKind.CONCEPT},
        {
            "philosophical-concept",
            "philosopher",
            "school",
            "thinker",
            "intellectual-tradition",
            "question",
        },
    ),
    "psychology": (
        "Psychology",
        {ItemKind.CONCEPT},
        {"psychological-concept", "psychologist"},
    ),
    "activities": ("Activities", {ItemKind.ACTIVITY}, None),
    "experiences": (
        "Experiences",
        {ItemKind.ACTIVITY},
        {"outdoor", "cultural", "everyday"},
    ),
    "learning": ("Learning resources", {ItemKind.LEARNING}, None),
    "collections": ("Public collections", set(), None),
    "people": ("Related people", {ItemKind.PERSON}, None),
    "unexpected": ("Unexpected discoveries", None, None),
}


def category_matches(item, category):
    if category not in CATEGORIES:
        return True
    if category == "cuisine" and item.kind == ItemKind.PLACE:
        return item.subtype == "restaurant"
    _, kinds, subtypes = CATEGORIES[category]
    return (kinds is None or item.kind in kinds) and (
        subtypes is None or item.subtype in subtypes
    )
