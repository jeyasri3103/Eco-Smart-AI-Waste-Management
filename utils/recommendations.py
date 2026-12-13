"""
utils/recommendations.py
========================
Static knowledge base for ECO SMART AI.

This file holds the *seed data* that database.py inserts into SQLite:
  * WASTE_CATEGORIES   - the five waste classes and their properties
  * RECOMMENDATIONS    - smart recycle / reuse / dispose / avoid advice
  * AWARENESS_CONTENT  - environmental articles, quick tips and facts

After seeding, the application reads everything from the database, so an
administrator can edit the content without touching code.

NOTE: Decomposition times are commonly cited estimates that vary with
conditions. They are for education, not scientific measurement.
"""

# ----------------------------------------------------------------------
# Waste categories (slug MUST match the model's class labels)
# ----------------------------------------------------------------------
WASTE_CATEGORIES = [
    {
        "slug": "glass",
        "name": "Glass",
        "description": (
            "Bottles, jars and containers made from melted sand, soda ash and "
            "limestone. Glass can be recycled endlessly without losing quality."
        ),
        "color": "#14b8a6",
        "icon": "bi-cup-fill",
        "bin_type": "Blue bin - Dry waste",
        "decomposition_time": "Up to ~1 million years (estimated)",
        "recyclable": True,
        "eco_tip": (
            "Rinse bottles and jars and remove lids before recycling. Never mix "
            "them with ceramics, mirrors or window glass."
        ),
    },
    {
        "slug": "metal",
        "name": "Metal",
        "description": (
            "Aluminium cans, steel tins, foil and scrap metal. Recycling metal "
            "saves large amounts of energy compared with mining new ore."
        ),
        "color": "#64748b",
        "icon": "bi-gear-fill",
        "bin_type": "Blue bin - Dry waste",
        "decomposition_time": "50 - 200 years depending on the metal (estimated)",
        "recyclable": True,
        "eco_tip": (
            "Crush cans to save space, and keep aerosol cans and batteries out "
            "of the regular metal bin."
        ),
    },
    {
        "slug": "organic",
        "name": "Organic",
        "description": (
            "Food scraps, vegetable peels, garden trimmings and other "
            "biodegradable material that can be turned into compost."
        ),
        "color": "#16a34a",
        "icon": "bi-flower1",
        "bin_type": "Green bin - Wet waste",
        "decomposition_time": "A few days to several months",
        "recyclable": True,
        "eco_tip": (
            "Compost kitchen scraps into natural fertiliser, and keep meat, "
            "dairy and oily food out of a home compost pile."
        ),
    },
    {
        "slug": "paper",
        "name": "Paper",
        "description": (
            "Newspapers, cardboard, office paper, magazines and cartons made "
            "from wood fibre."
        ),
        "color": "#f59e0b",
        "icon": "bi-file-earmark-text-fill",
        "bin_type": "Blue bin - Dry waste",
        "decomposition_time": "2 - 6 weeks for paper; a few months for cardboard",
        "recyclable": True,
        "eco_tip": (
            "Keep paper clean and dry. Greasy pizza boxes and used tissues "
            "should not go into the recycling bin."
        ),
    },
    {
        "slug": "plastic",
        "name": "Plastic",
        "description": (
            "Bottles, bags, packaging and containers made from synthetic "
            "polymers derived from petroleum."
        ),
        "color": "#3b82f6",
        "icon": "bi-cup-straw",
        "bin_type": "Blue bin - Dry waste",
        "decomposition_time": "20 - 500+ years depending on the item (estimated)",
        "recyclable": True,
        "eco_tip": (
            "Check the resin code (1-7) on the item, rinse containers before "
            "recycling, and avoid single-use plastics where possible."
        ),
    },
]

# ----------------------------------------------------------------------
# Recommendation types: display metadata used by templates / JS
# ----------------------------------------------------------------------
REC_TYPE_META = {
    "recycle": {"label": "Recycle", "icon": "bi-recycle",         "color": "#16a34a"},
    "reuse":   {"label": "Reuse",   "icon": "bi-arrow-repeat",    "color": "#0ea5e9"},
    "dispose": {"label": "Dispose", "icon": "bi-trash3-fill",     "color": "#f59e0b"},
    "avoid":   {"label": "Avoid",   "icon": "bi-slash-circle-fill", "color": "#ef4444"},
}

# ----------------------------------------------------------------------
# Smart recommendations: (rec_type, title, description) per category
# ----------------------------------------------------------------------
RECOMMENDATIONS = {
    "plastic": [
        ("recycle", "Rinse and sort by resin code",
         "Empty and rinse bottles and containers, then place them in the dry-waste "
         "recycling bin. Resin codes 1 (PET) and 2 (HDPE) are the most widely recycled."),
        ("recycle", "Follow local cap and label rules",
         "Some recyclers want caps left on, others want them removed. Peel off loose "
         "labels and sleeves where possible."),
        ("reuse", "Turn bottles into planters",
         "Cut clean PET bottles to make seedling pots, self-watering planters or "
         "hanging gardens."),
        ("reuse", "Reuse sturdy tubs and jars",
         "Wash and reuse plastic tubs for storing grains, screws, craft supplies or lunch."),
        ("dispose", "Never burn plastic",
         "Burning releases toxic fumes. Place non-recyclable plastic such as chip packets "
         "and multilayer sachets in dry waste for authorised collection."),
        ("avoid", "Cut down on single-use plastic",
         "Carry a reusable bottle, cloth bag and cutlery set, and refuse plastic straws "
         "and carry bags."),
    ],
    "paper": [
        ("recycle", "Keep paper clean and dry",
         "Sort newspapers, office paper and magazines into the dry-waste bin. Wet or "
         "greasy paper damages the recycling process."),
        ("recycle", "Flatten cardboard boxes",
         "Break down boxes and remove tape and plastic inserts so they take less space "
         "and are easier to process."),
        ("reuse", "Use the blank side",
         "Turn single-sided printouts into notepads, rough work sheets or to-do lists."),
        ("reuse", "Craft with old paper",
         "Use newspapers and magazines for gift wrapping, papier-mache or seed-starting pots."),
        ("dispose", "Compost plain shredded paper",
         "Uncoated, plain paper can be shredded and mixed into compost as a carbon-rich "
         "'brown' material."),
        ("avoid", "Go digital where you can",
         "Choose e-bills, digital notes and double-sided printing to reduce paper use."),
    ],
    "metal": [
        ("recycle", "Rinse tins and cans",
         "Empty food and drink cans, give them a quick rinse and place them in the "
         "dry-waste recycling bin."),
        ("recycle", "Separate aluminium and steel",
         "A magnet sticks to steel but not aluminium. Separating them helps recyclers "
         "process each metal efficiently."),
        ("reuse", "Make desk organisers",
         "Clean tin cans (with smooth edges) make pen holders, plant pots or lanterns."),
        ("reuse", "Repair before replacing",
         "Metal utensils, tools and furniture can often be repaired, repainted or "
         "repurposed instead of discarded."),
        ("dispose", "Hand scrap to registered dealers",
         "Large metal items should go to authorised scrap collectors who send them to "
         "proper recycling facilities."),
        ("avoid", "Keep hazardous metal items separate",
         "Do not put aerosol cans, batteries or paint tins in the regular bin. Take them "
         "to a hazardous-waste collection point."),
    ],
    "glass": [
        ("recycle", "Rinse and remove lids",
         "Empty bottles and jars, rinse them and remove metal or plastic lids before "
         "placing them in the dry-waste recycling bin."),
        ("recycle", "Sort by colour if required",
         "Some collection centres separate clear, green and brown glass to keep the "
         "recycled product pure."),
        ("reuse", "Reuse jars for storage",
         "Glass jars are ideal for spices, pickles, homemade preserves and pantry storage."),
        ("reuse", "Upcycle into decor",
         "Bottles can become vases, candle holders or lamps with a little creativity."),
        ("dispose", "Wrap broken glass safely",
         "Wrap broken pieces in thick paper, label the package 'broken glass' and keep it "
         "separate to protect waste handlers."),
        ("avoid", "Do not mix with other glass-like items",
         "Ceramics, mirrors, light bulbs and window glass melt at different temperatures "
         "and contaminate recycled glass."),
    ],
    "organic": [
        ("recycle", "Compost at home or in your community",
         "Turn fruit and vegetable scraps, tea leaves and garden trimmings into nutrient-rich "
         "compost for plants."),
        ("recycle", "Use community biogas or composting units",
         "If you lack space, send wet waste to local composting or biogas facilities."),
        ("reuse", "Use trimmings in cooking",
         "Vegetable ends and peels can flavour homemade stock before they are composted."),
        ("reuse", "Make garden mulch",
         "Dry leaves and plant clippings protect soil, retain moisture and suppress weeds."),
        ("dispose", "Use the green wet-waste bin",
         "Place food waste in the green bin without plastic bags so it can be composted."),
        ("avoid", "Reduce food waste",
         "Plan meals, store food properly and keep meat, dairy and oily leftovers out of "
         "home compost to avoid odours and pests."),
    ],
}

# ----------------------------------------------------------------------
# Environmental awareness content (articles, quick tips and facts)
# ----------------------------------------------------------------------
AWARENESS_CONTENT = [
    # ----- Articles -----
    {
        "content_type": "article",
        "slug": "the-3rs-reduce-reuse-recycle",
        "title": "The 3Rs: Reduce, Reuse, Recycle",
        "summary": "The simple waste hierarchy that helps every household cut its footprint.",
        "icon": "bi-recycle",
        "content": (
            "The 3Rs are a priority list, not three equal choices. Reducing comes first "
            "because the cleanest waste is the waste never created.\n\n"
            "Reuse comes second: repairing, refilling and repurposing items keeps them in "
            "circulation and saves the energy needed to make new products.\n\n"
            "Recycling is the last step. It still matters, but it requires energy and "
            "careful sorting. Clean, correctly segregated materials are far more likely "
            "to be recycled successfully."
        ),
    },
    {
        "content_type": "article",
        "slug": "why-waste-segregation-matters",
        "title": "Why Waste Segregation Matters",
        "summary": "Separating wet and dry waste at the source is the foundation of recycling.",
        "icon": "bi-diagram-3-fill",
        "content": (
            "When food waste is mixed with paper, plastic and glass, much of the dry waste "
            "becomes dirty and unrecyclable. Segregating at home keeps materials clean "
            "and valuable.\n\n"
            "Separated organic waste can be composted or used for biogas, while dry "
            "recyclables can be sent to processing centres. This also reduces the volume "
            "that ends up in landfills.\n\n"
            "ECO SMART AI helps you identify the material quickly so you can place it in "
            "the right bin with confidence."
        ),
    },
    {
        "content_type": "article",
        "slug": "plastic-pollution-facts-and-solutions",
        "title": "Plastic Pollution: Facts and Solutions",
        "summary": "Why plastic lingers in nature and what individuals can do about it.",
        "icon": "bi-droplet-half",
        "content": (
            "Plastic is durable and cheap, which makes it useful and also a long-lasting "
            "pollutant. Instead of disappearing, it breaks into smaller fragments called "
            "microplastics that spread through soil, rivers and oceans.\n\n"
            "Solutions start with refusing unnecessary single-use items, choosing reusable "
            "bottles and bags, and supporting products with less packaging.\n\n"
            "For plastic you do use, rinse it and place it in the dry-waste recycling "
            "stream rather than burning or dumping it."
        ),
    },
    {
        "content_type": "article",
        "slug": "composting-at-home-beginners-guide",
        "title": "Composting at Home: A Beginner's Guide",
        "summary": "Turn kitchen scraps into free fertiliser with a simple balance of greens and browns.",
        "icon": "bi-flower2",
        "content": (
            "Good compost needs a balance of 'greens' (fruit and vegetable scraps, tea "
            "leaves) and 'browns' (dry leaves, shredded plain paper, cardboard). Aim for "
            "more browns than greens to avoid odours.\n\n"
            "Keep the pile slightly moist, like a wrung-out sponge, and turn it every "
            "week or two to add air. Avoid meat, dairy and oily food in home compost.\n\n"
            "In a few months you will have dark, crumbly compost that improves soil and "
            "reduces the waste you send to landfill."
        ),
    },
    {
        "content_type": "article",
        "slug": "understanding-recycling-symbols",
        "title": "Understanding Recycling Symbols",
        "summary": "A quick guide to the numbers and arrows printed on packaging.",
        "icon": "bi-info-circle-fill",
        "content": (
            "Many plastic items carry a triangle of arrows with a number from 1 to 7. "
            "This resin code tells recyclers what plastic the item is made of. Codes 1 "
            "(PET) and 2 (HDPE) are the most commonly accepted.\n\n"
            "The symbol does not always mean the item can be recycled locally. Collection "
            "systems differ, so check which materials your local service accepts.\n\n"
            "When unsure, a clean and empty container is always more likely to be "
            "accepted than a dirty one."
        ),
    },
    # ----- Quick tips -----
    {
        "content_type": "tip",
        "slug": "tip-segregate-at-source",
        "title": "Segregate at source",
        "summary": "Keep wet and dry waste in separate bins from the moment you throw it away.",
        "icon": "bi-trash3-fill",
        "content": "Two bins at home (wet and dry) make recycling dramatically easier.",
    },
    {
        "content_type": "tip",
        "slug": "tip-rinse-before-recycling",
        "title": "Rinse before you recycle",
        "summary": "A quick rinse stops food residue from contaminating clean recyclables.",
        "icon": "bi-droplet-fill",
        "content": "Food residue can cause a whole batch of recyclables to be rejected.",
    },
    {
        "content_type": "tip",
        "slug": "tip-carry-reusables",
        "title": "Carry reusables",
        "summary": "Keep a cloth bag and a bottle with you to avoid single-use plastic.",
        "icon": "bi-bag-heart-fill",
        "content": "A reusable bag and bottle can replace hundreds of disposable items a year.",
    },
    {
        "content_type": "tip",
        "slug": "tip-start-a-compost-pot",
        "title": "Start a small compost pot",
        "summary": "Even a balcony bin can turn kitchen scraps into fertiliser.",
        "icon": "bi-flower3",
        "content": "A ventilated bucket with dry leaves and scraps is enough to begin composting.",
    },
    {
        "content_type": "tip",
        "slug": "tip-repair-before-replace",
        "title": "Repair before you replace",
        "summary": "Fixing an item keeps it out of the waste stream and saves resources.",
        "icon": "bi-tools",
        "content": "Shoes, bags, appliances and furniture can often be repaired cheaply.",
    },
    {
        "content_type": "tip",
        "slug": "tip-buy-only-what-you-need",
        "title": "Buy only what you need",
        "summary": "Planning purchases reduces both packaging and food waste.",
        "icon": "bi-cart-check-fill",
        "content": "A shopping list is one of the easiest ways to cut household waste.",
    },
    # ----- Facts -----
    {
        "content_type": "fact",
        "slug": "fact-glass-endless-recycling",
        "title": "Glass can be recycled endlessly",
        "summary": "Glass can be melted and reformed again and again without losing purity or quality.",
        "icon": "bi-cup-fill",
        "content": "Glass is a truly circular material when it is collected and sorted properly.",
    },
    {
        "content_type": "fact",
        "slug": "fact-aluminium-energy-saving",
        "title": "Aluminium saves huge energy",
        "summary": "Recycling aluminium uses roughly 95% less energy than producing it from raw ore.",
        "icon": "bi-lightning-charge-fill",
        "content": "This is one of the biggest energy savings of any common recycled material.",
    },
    {
        "content_type": "fact",
        "slug": "fact-paper-recycling-cycles",
        "title": "Paper fibres wear out",
        "summary": "Paper fibres can usually be recycled about 5 to 7 times before they become too short to reuse.",
        "icon": "bi-file-earmark-text-fill",
        "content": "That is why fresh fibre and careful recycling both remain important.",
    },
    {
        "content_type": "fact",
        "slug": "fact-landfill-methane",
        "title": "Landfilled food makes methane",
        "summary": "Food waste buried in landfills decomposes without oxygen and releases methane, a potent greenhouse gas.",
        "icon": "bi-cloud-haze2-fill",
        "content": "Composting food waste avoids most of these methane emissions.",
    },
    {
        "content_type": "fact",
        "slug": "fact-plastic-microplastics",
        "title": "Plastic never truly disappears",
        "summary": "Many plastic items take hundreds of years to break down, and they fragment into microplastics.",
        "icon": "bi-exclamation-triangle-fill",
        "content": "Reducing plastic use is more effective than cleaning it up later.",
    },
    {
        "content_type": "fact",
        "slug": "fact-steel-most-recycled",
        "title": "Steel is a recycling champion",
        "summary": "Steel is among the most recycled materials in the world, and it keeps its strength when recycled.",
        "icon": "bi-gear-wide-connected",
        "content": "Magnets make steel easy to separate from mixed waste streams.",
    },
]


# ----------------------------------------------------------------------
# Small helper functions (used for fallbacks and tests)
# ----------------------------------------------------------------------
def get_category_info(slug):
    """Return the static category dictionary for a slug, or None."""
    for category in WASTE_CATEGORIES:
        if category["slug"] == slug:
            return category
    return None


def get_static_recommendations(slug):
    """Return a list of {'type', 'title', 'description'} dicts for a slug."""
    items = RECOMMENDATIONS.get(slug, [])
    return [{"type": t, "title": title, "description": desc} for t, title, desc in items]