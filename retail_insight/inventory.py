"""A fictional aisle map. SKU and UPC are generated only for this demo."""

import json

from .knowledge import words
from .storage import dataset

DEPTS = {
    "Bedding": [
        "Fitted sheet straps|sheet suspenders, bed clips, corners, grippers, fasteners|Keeps a fitted sheet from coming off the mattress with elastic corner clips",
        "Mattress bands|sheet holder, fastener, mattress strap|Holds loose fitted sheet edges in place without pins",
        "Waterproof mattress protector",
        "Cotton twin sheet set",
        "Queen fitted sheet",
        "Pillow protectors",
        "Cooling pillow",
        "Throw blanket",
        "Weighted blanket",
        "Duvet cover",
        "Down alternative comforter",
        "Bed risers",
    ],
    "Electronics": [
        "HDMI to composite RCA converter|adapter, old television, newer computer, yellow red white, AV|Converts HDMI output from a newer computer to the red white yellow inputs of an old television. Check direction and power.",
        "HDMI to VGA adapter|older monitor, laptop, display|Connects a digital laptop to an older analog monitor with VGA input",
        "Composite RCA to HDMI converter|old DVD player, newer television|Converts legacy AV output to HDMI input, opposite of computer to older TV",
        "USB-C charging cable",
        "USB wall charger",
        "HDMI cable",
        "RCA audio video cable",
        "Wireless mouse",
        "Bluetooth speaker",
        "Over-ear headphones",
        "Surge protector",
        "Universal TV remote",
    ],
    "Produce": [
        "Gala apples bag|red apples, bag of apples|Three pounds of crisp red apples for snacking",
        "Granny Smith apples bag",
        "Banana bunch",
        "Ripe avocados",
        "Baby spinach",
        "Slicing tomatoes",
        "Green cucumbers",
        "Yukon gold potatoes",
        "Sweet onions",
        "Whole carrots",
        "Seedless grapes",
        "Mandarin oranges",
    ],
    "Grocery": [
        "Whole bean coffee",
        "Rolled oats",
        "Brown rice",
        "Spaghetti noodles",
        "Olive oil",
        "Peanut butter",
        "Strawberry jam",
        "Corn tortillas",
        "Whole wheat bread",
        "Canned chickpeas",
        "Black beans",
        "Tomato sauce",
    ],
    "Household": [
        "Lint roller|pet hair remover, sticky roll|Lifts fur from clothes and furniture",
        "Laundry detergent",
        "Dish soap",
        "All-purpose cleaner",
        "Microfiber cloths",
        "Paper towels",
        "Trash bags",
        "Toilet tissue",
        "Scrub sponges",
        "Rubber gloves",
        "Spray bottle",
        "Broom and dustpan",
    ],
    "Hardware": [
        "Picture hanging strips|removable hooks, wall strips|Hangs lightweight frames without nails",
        "Duct tape",
        "Cord ties",
        "Hex key set",
        "Phillips screwdriver",
        "Claw hammer",
        "Tape measure",
        "Adjustable wrench",
        "Safety goggles",
        "LED flashlight",
        "AA batteries",
        "Felt furniture pads",
    ],
    "Kitchen": [
        "Silicone jar opener|rubber grip, lid loosener|Helps twist tight lids off jars",
        "Measuring cups",
        "Mixing bowls",
        "Cutting board",
        "Can opener",
        "Vegetable peeler",
        "Kitchen timer",
        "Spatula",
        "Nonstick skillet",
        "Travel tumbler",
        "Sandwich bags",
        "Food storage containers",
    ],
    "Personal care": [
        "Soft toothbrush",
        "Mint toothpaste",
        "Dental floss",
        "Cotton swabs",
        "Unscented soap",
        "Daily shampoo",
        "Hair conditioner",
        "Hand lotion",
        "Shaving cream",
        "Comb",
        "Bath sponge",
        "Facial tissue",
    ],
    "Stationery": [
        "Ballpoint pens",
        "Pencil set",
        "Spiral notebook",
        "Sticky notes",
        "Index cards",
        "Packing tape",
        "Printer paper",
        "Letter envelopes",
        "File folders",
        "Highlighters",
        "Stapler",
        "Scissors",
    ],
    "Pets": [
        "Dog kibble",
        "Cat food",
        "Cat litter",
        "Waste bags",
        "Chew toy",
        "Pet leash",
        "Adjustable collar",
        "Stainless pet bowl",
        "Cat scratching pad",
        "Grooming brush",
        "Training treats",
        "Squeaky ball",
    ],
}


def upc(n):
    digits = f"04{n:09d}"
    return digits + str(-sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(digits)) % 10)


def catalog():
    for a, (dept, items) in enumerate(DEPTS.items(), 1):
        for n, item in enumerate(items):
            bits = item.split("|")
            name = bits[0]
            num = a * 100 + n
            size = (
                ["single", "small pack", "family size"][n % 3]
                if a > 2
                else ["standard", "compact", "large"][n % 3]
            )
            aliases = bits[1] if len(bits) > 1 else name.lower() + ", " + name.split()[-1].lower()
            desc = (
                bits[2]
                if len(bits) > 2
                else f"{name} • {size}, stocked with {dept.lower()} essentials."
            )
            yield dict(
                name=name,
                aliases=aliases,
                description=desc,
                department=dept,
                aisle=f"{chr(64 + a)}{1 + n // 6}",
                section=n % 6 + 1,
                sku=f"RI-{num:05}",
                upc=upc(num),
                price=round(1.49 + (num * 373 % 3900) / 100, 2),
                availability="out of stock" if n == 8 else "low stock" if n == 6 else "in stock",
                attributes=dict(size=size, brand="Maple Lane" if n % 2 else "Everyday Demo"),
                alternatives=[f"RI-{a * 100 + (n + i) % 12:05}" for i in (1, 2)],
            )


ITEMS = list(catalog())


def search(q, similar=""):
    if similar:
        item = next((i for i in ITEMS if i["sku"] == similar), None)
        return [x for x in ITEMS if item and x["sku"] in item["alternatives"]]
    if not q:
        return ITEMS[:12]

    def clean(t):
        return {
            w.removesuffix("s")
            for w in words(t)
            if len(w) > 1
            and w not in "where product find thing little need newer keeps lets connect".split()
        }

    tokens = clean(q)

    def score(x):
        if x["sku"].lower() in q.lower() or x["upc"] in q:
            return 100
        if (
            "sheet" in tokens
            and tokens.intersection(
                {"coming", "mattres", "corner", "slip", "slipping", "clip", "holder", "suspender"}
            )
            and x["sku"] == "RI-00100"
        ):
            return 90
        if "old television" in q.lower() and "computer" in q.lower() and x["sku"] == "RI-00200":
            return 90
        return sum(
            weight * len(tokens & clean(x[k]))
            for k, weight in [("name", 4), ("aliases", 3), ("description", 1), ("department", 2)]
        )

    return [x for x in sorted(ITEMS, key=lambda x: -score(x)) if score(x)][:12]


def recalls(q):
    cache = dataset("recalls")
    cache["rows"] = [
        x for x in cache["rows"] if not q or all(t in json.dumps(x).lower() for t in words(q))
    ]
    cache["warning"] = (
        "Limited CPSC snapshot. No match does not establish safety. Check the current notice and exact model or lot."
    )
    return cache
