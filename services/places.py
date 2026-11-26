
import requests
import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GOOGLE_MAPS_API_KEY")

BASE_URL = "https://places.googleapis.com/v1"


def search_places(query, latitude=None, longitude=None):

    url = f"{BASE_URL}/places:searchText"

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": API_KEY,
        "X-Goog-FieldMask": (
            "places.displayName,"
            "places.formattedAddress,"
            "places.rating,"
            "places.id"
        )
    }

    data = {
        "textQuery": query,
        "maxResultCount": 10
    }

    # Use the user's actual coordinates when available
    if latitude is not None and longitude is not None:

        data["locationBias"] = {
            "circle": {
                "center": {
                    "latitude": latitude,
                    "longitude": longitude
                },
                "radius": 10000
            }
        }

    response = requests.post(
        url,
        headers=headers,
        json=data,
        timeout=20
    )

    response.raise_for_status()

    return response.json()


def get_place_details(place_id):

    url = f"{BASE_URL}/places/{place_id}"

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": API_KEY,
        "X-Goog-FieldMask": (
            "id,"
            "displayName,"
            "formattedAddress,"
            "rating,"
            "userRatingCount,"
            "websiteUri,"
            "nationalPhoneNumber"
        )
    }

    response = requests.get(
        url,
        headers=headers,
        timeout=20
    )

    response.raise_for_status()

    return response.json()


def format_place_details(place):

    return {
        "name": place.get("displayName", {}).get("text"),
        "address": place.get("formattedAddress"),
        "rating": place.get("rating"),
        "total_reviews": place.get("userRatingCount"),
        "website": place.get("websiteUri"),
        "phone": place.get("nationalPhoneNumber")
    }


def search_and_format(query, latitude=None, longitude=None):

    results = search_places(
        query,
        latitude,
        longitude
    )

    places = results.get("places", [])

    formatted_places = []

    for place in places:

        place_id = place.get("id")

        if not place_id:
            continue

        details = get_place_details(place_id)

        formatted_places.append(
            format_place_details(details)
        )

    return formatted_places
