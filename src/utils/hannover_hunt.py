"""
The built-in MVP hunt.

Coordinates are taken from the German Wikipedia articles of the landmarks. The radius
is widened for large buildings; check all values on site.
"""

from src.models import Challenge, Hunt

HANNOVER_HUNT = Hunt(
    id="hannover-city-centre-v1",
    name="Hannover City Centre",
    challenges=(
        Challenge(
            id="marktkirche",
            name="Marktkirche",
            description="Photograph the brick tower of the Market Church.",
            latitude=52.37167,
            longitude=9.73500,
            radius=75,
        ),
        Challenge(
            id="aegidienkirche",
            name="Aegidienkirche",
            description="Capture the war memorial ruin of the Aegidien Church.",
            latitude=52.36944,
            longitude=9.73917,
        ),
        Challenge(
            id="neues-rathaus",
            name="Neues Rathaus",
            description="Take a picture of the dome of the New Town Hall.",
            latitude=52.36722,
            longitude=9.73750,
            points=20,
            radius=120,
        ),
    ),
)
