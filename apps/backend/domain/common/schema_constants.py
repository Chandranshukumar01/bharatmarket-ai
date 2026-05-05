"""Shared schema constants and boundary validation types.
Used across Search, Campaign, and Segment domain entities.
"""

from typing import Literal

# 2026 P1 UPGRADE: Strict enums for boundary validation
# FastAPI will auto-reject any value not in these sets with 422 error
ALLOWED_CITIES = Literal[
    "delhi", "mumbai", "bangalore", "hyderabad", "chennai", "kolkata",
    "jaipur", "pune", "lucknow", "kanpur", "nagpur", "indore", "thane", "ahmedabad", "surat",
    "bhopal", "visakhapatnam", "vadodara", "firozabad", "ludhiana", "patna",
    "agra", "nashik", "faridabad", "meerut", "rajkot", "kalyan", "vasai",
    "varanasi", "srinagar", "aurangabad", "dhanbad", "amritsar", "navi mumbai",
    "allahabad", "ranchi", "howrah", "coimbatore", "jabalpur", "gwalior",
    "vijayawada", "jodhpur", "madurai", "raipur", "kota", "guwahati",
    "chandigarh", "solapur", "hubli", "tiruchirappalli", "tiruppur",
    "gorakhpur", "mysore", "trivandrum", "bareilly", "kozhikode", "salem",
    "tirunelveli", "malappuram", "thoothukudi", "ujjain", "bhubaneswar",
    "kochi", "jamshedpur", "guntur",
]

ALLOWED_BUSINESS_TYPES = Literal[
    "retail", "grocery", "pharmacy", "jewelry", "clothing", "electronics",
    "restaurant", "cafe", "bakery", "salon", "spa", "fitness", "gym",
    "education", "coaching", "tuition", "real estate", "automotive",
    "service", "repair", "technology", "software", "ecommerce",
    "manufacturing", "wholesale", "logistics", "transport", "healthcare",
    "dental", "medical", "legal", "financial", "accounting", "consulting",
    "marketing", "advertising", "construction", "interior", "furniture",
    "textile", "handicraft", "agriculture", "dairy", "poultry",
]

ALLOWED_FESTIVALS = Literal[
    "diwali", "diwali_2024", "holi", "holi_2024", "eid", "eid_2024",
    "christmas", "christmas_2024", "durga_puja", "durga_puja_2024",
    "ganesh_chaturthi", "ganesh_chaturthi_2024", "navratri", "navratri_2024",
    "dussehra", "dussehra_2024", "janmashtami", "janmashtami_2024",
    "shivaratri", "shivaratri_2024", "pongal", "pongal_2024",
    "onam", "onam_2024", "bihu", "bihu_2024", "baisakhi", "baisakhi_2024",
    "raksha_bandhan", "raksha_bandhan_2024", "karwa_chauth", "karwa_chauth_2024",
    "teej", "teej_2024", "lohri", "lohri_2024", "makar_sankranti", "makar_sankranti_2024",
    "gudi_padwa", "gudi_padwa_2024", "ugadi", "ugadi_2024", "vishu", "vishu_2024",
    "dhanteras", "dhanteras_2024", "new_year", "new_year_2024",
]

ALLOWED_LANGUAGES = Literal[
    "hindi", "english", "tamil", "telugu", "marathi", "gujarati",
    "bengali", "kannada", "malayalam", "punjabi", "urdu", "odia",
]

ALLOWED_CHANNELS = Literal["whatsapp", "sms", "email", "local_newspaper"]
ALLOWED_TONES = Literal["traditional", "modern", "urgent", "balanced", "festive"]
