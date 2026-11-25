
import requests
import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GOOGLE_MAPS_API_KEY")


def search_places(query):

    url = "https://places.googleapis.com/v1/places:searchText"

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": API_KEY,
        "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.rating,places.id"
    }

    data = {
        "textQuery": query
    }

    response = requests.post(url, headers=headers, json=data)
    response.raise_for_status()

    return response.json()


def get_place_details(place_id):

    url = f"https://places.googleapis.com/v1/places/{place_id}"

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": API_KEY,
        "X-Goog-FieldMask": "id,displayName,formattedAddress,rating,userRatingCount,websiteUri,nationalPhoneNumber"
    }

    response = requests.get(url, headers=headers)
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


def search_and_format(query):

    results = search_places(query)

    places = results.get("places", [])

    formatted_places = []

    for place in places:

        place_id = place.get("id")

        details = get_place_details(place_id)

        formatted_places.append(
            format_place_details(details)
        )

    return formatted_places
