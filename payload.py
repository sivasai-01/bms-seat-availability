"""Edit this file to configure BookMyShow checks and ntfy alerts.

Keep this file private: NTFY_TOPIC is a credential.
"""

NTFY_SERVER = "https://ntfy.sh"
NTFY_TOPIC = "saibms"

# Add one dictionary per show. Keep WATCHES = [] until configured.
# Copy this example into the list and replace its values:
# {
#     "url": "https://in.bookmyshow.com/movies/.../seat-layout/...",
#     "movie": "Movie name",
#     "theatre": "Cinema name",
#     "screen": "Screen 2",
#     "date": "2026-12-31",
#     "showtime": "7:30 PM",
#     "filters_enabled": True,
#     "row": "B",
#     "seat_range": "4-12",
#     "min_consecutive": 2,
# }
WATCHES = [
{
    "url": "https://in.bookmyshow.com/movies/HYD/seat-layout/ET00526336/ALUC/8032/20261220",
    "movie": "Avengers: Doomsday",
    "theatre": "Allu Cinemas: Kokapet",
    "screen": "Dolby Cinema",
    "date": "2026-12-20",
    "showtime": "7:45 PM",
    "filters_enabled": True,
    "row": "A-J",
    "seat_range": "12-25",
    "min_consecutive": 4,
},
]
