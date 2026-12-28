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
    "url": "https://in.bookmyshow.com/movies/hyd/seat-layout/ET00526713/AMBH/124783/20261228",
    "movie": "Rendu Aakasalu",
    "theatre": "AMB Cinemas",
    "screen": "Normal Screen",
    "date": "2026-12-28",
    "showtime": "10:45 PM",
    "filters_enabled": False,
    "row": "A-J",
    "seat_range": "12-25",
    "min_consecutive": 4,
},
    {
    "url": "https://in.bookmyshow.com/movies/hyd/seat-layout/ET00526713/IPRS/19337/20261228",
    "movie": "Rendu Aakasalu",
    "theatre": "Inox prism",
    "screen": "Normal Screen",
    "date": "2026-12-28",
    "showtime": "10:45 PM",
    "filters_enabled": True,
    "row": "B-H",
    "seat_range": "6-19",
    "min_consecutive": 2,
},
]
