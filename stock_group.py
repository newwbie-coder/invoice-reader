DEFAULT_STOCK_GROUP = "TOYS"

STOCK_GROUP_RULES = (
    (("doll", "dolls", "barbie", "baby doll"), "DOLLS"),
    (("car", "cars", "jeep", "truck", "speed car", "toy car", "vehicle"), "CARS"),
    (("ball", "balls", "mm ball"), "BALLS"),
    (("gun", "pistol", "rifle", "revolver", "shooter"), "GUNS"),
    (("puzzle", "jigsaw"), "PUZZLES"),
    (("block", "blocks", "lego", "brick"), "BLOCKS"),
    (("soft toy", "plush", "teddy", "stuffed"), "SOFT TOYS"),
    (("card", "cards", "sticky"), "CARDS"),
    (("cycle", "scooter", "bike"), "RIDEONS"),
    (("train", "engine"), "TRAINS"),
    (("kitchen", "utensil", "cooking set"), "KITCHEN SET"),
)


def infer_stock_group(item_name):

    name = str(item_name or "").strip().lower()
    if not name:
        return DEFAULT_STOCK_GROUP

    for keywords, group in STOCK_GROUP_RULES:
        if any(keyword in name for keyword in keywords):
            return group

    return DEFAULT_STOCK_GROUP
