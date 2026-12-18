"""
Tool use with REAL weather data.

How the pieces fit together:
  1. We describe a tool ("get_weather") to Claude: its name, what it does, and its inputs.
  2. Claude reads the user's question and, if it needs weather, replies with a
     tool_use block: "please call get_weather with city='San Francisco'".
     Claude does NOT run anything - it only asks.
  3. OUR code runs the tool: it calls the free Open-Meteo API (no API key needed).
  4. We send the result back to Claude as a tool_result.
  5. Claude writes the final answer from that data.
  Steps 2-4 repeat in a loop until Claude stops asking for tools.
"""

import json
import os

import anthropic
import httpx2
from anthropic.types import MessageParam, ToolParam, ToolResultBlockParam
from dotenv import load_dotenv

load_dotenv()  # pull ANTHROPIC_API_KEY etc. from .env into the environment

MODEL = "claude-opus-5-5"

# ANTHROPIC_API_KEY is read from the environment automatically.
# Our key isn't scoped to one workspace, so every request must name the workspace.
workspace_id = os.getenv("ANTHROPIC_WORKSPACE_ID", "").strip()
client = anthropic.Anthropic(
    default_headers={"anthropic-workspace-id": workspace_id} if workspace_id else None,
)


# ---------------------------------------------------------------------------
# Part 1: the real weather code (plain Python - nothing Claude-specific here)
# ---------------------------------------------------------------------------

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Open-Meteo returns a numeric "WMO weather code" for sky conditions.
# This turns the common ones into words.
WEATHER_CODES = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    48: "freezing fog",
    51: "light drizzle",
    53: "drizzle",
    55: "heavy drizzle",
    61: "light rain",
    63: "rain",
    65: "heavy rain",
    71: "light snow",
    73: "snow",
    75: "heavy snow",
    80: "rain showers",
    81: "heavy rain showers",
    82: "violent rain showers",
    95: "thunderstorm",
    96: "thunderstorm with hail",
    99: "severe thunderstorm with hail",
}


def degrees_to_compass(degrees: float) -> str:
    """Turn a wind direction in degrees (0-360) into N, NE, E, ... ."""
    points = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return points[round(degrees / 45) % 8]


def get_weather(city: str) -> dict:
    """Look up the current weather for a city name. Raises ValueError if not found."""
    # Step A: city name -> latitude/longitude (the weather API needs coordinates).
    geo = httpx2.get(GEOCODE_URL, params={"name": city, "count": 1}, timeout=10)
    geo.raise_for_status()
    matches = geo.json().get("results")
    if not matches:
        raise ValueError(f"Could not find a place called '{city}'.")
    place = matches[0]

    # Step B: coordinates -> current weather, in Fahrenheit and mph.
    forecast = httpx2.get(
        FORECAST_URL,
        params={
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "current": ",".join(
                [
                    "temperature_2m",
                    "apparent_temperature",
                    "relative_humidity_2m",
                    "weather_code",
                    "cloud_cover",
                    "wind_speed_10m",
                    "wind_direction_10m",
                    "wind_gusts_10m",
                ]
            ),
            "temperature_unit": "fahrenheit",
            "wind_speed_unit": "mph",
        },
        timeout=10,
    )
    forecast.raise_for_status()
    now = forecast.json()["current"]

    # Step C: return only the fields we want Claude to see, with clear names.
    return {
        "location": f"{place['name']}, {place.get('admin1', '')}, {place.get('country', '')}",
        "observed_at": now["time"],  # local time of the reading
        "temperature_f": now["temperature_2m"],
        "feels_like_f": now["apparent_temperature"],
        "humidity_pct": now["relative_humidity_2m"],
        "conditions": WEATHER_CODES.get(now["weather_code"], f"code {now['weather_code']}"),
        "cloud_cover_pct": now["cloud_cover"],
        "wind_mph": now["wind_speed_10m"],
        "wind_gusts_mph": now["wind_gusts_10m"],
        "wind_direction": degrees_to_compass(now["wind_direction_10m"]),
    }


# ---------------------------------------------------------------------------
# Part 2: describe the tool to Claude
# ---------------------------------------------------------------------------

# Claude never sees the Python above. It only sees this description, and uses it
# to decide WHEN to call the tool and WHAT to pass in.
weather_tool: ToolParam = {
    "name": "get_weather",
    "description": (
        "Get the current weather for a city: temperature and feels-like (°F), "
        "humidity, sky conditions, cloud cover (%), wind speed and gusts (mph), "
        "and wind direction."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "city": {
                "type": "string",
                # The geocoder matches plain city names best, so say so.
                "description": "City name only, e.g. 'San Francisco' (no state or country).",
            },
        },
        "required": ["city"],
    },
}


def execute_tool(name: str, tool_input: dict) -> str:
    """Run the tool Claude asked for and return the result as a string (JSON)."""
    if name == "get_weather":
        return json.dumps(get_weather(tool_input["city"]))
    raise ValueError(f"Unknown tool: {name}")


# ---------------------------------------------------------------------------
# Part 3: the conversation loop
# ---------------------------------------------------------------------------

question = "What's the weather like in San Francisco right now? Include wind and cloud cover."
messages: list[MessageParam] = [{"role": "user", "content": question}]

while True:
    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        tools=[weather_tool],
        messages=messages,
    )

    # Claude is done asking for tools -> leave the loop and print the answer.
    if response.stop_reason != "tool_use":
        break

    # 1. Add Claude's turn to the conversation EXACTLY as it came back
    #    (it holds the tool_use blocks the results below refer to).
    messages.append({"role": "assistant", "content": response.content})

    # 2. Run every tool Claude asked for (there can be several in one turn).
    tool_results: list[ToolResultBlockParam] = []
    for block in response.content:
        if block.type != "tool_use":
            continue
        print(f"[Claude asked for {block.name}({block.input})]")
        try:
            result = execute_tool(block.name, block.input)
            tool_results.append(
                {"type": "tool_result", "tool_use_id": block.id, "content": result}
            )
        except Exception as e:
            # Tell Claude the tool failed instead of crashing. Claude can then
            # retry with different input or explain the problem to the user.
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": f"Error: {e}",
                    "is_error": True,
                }
            )

    # 3. Send ALL results back in ONE user message, then loop: Claude either
    #    asks for more tools or writes its final answer.
    messages.append({"role": "user", "content": tool_results})

# Anything other than "end_turn" (e.g. "max_tokens", "refusal") means the
# answer may be cut short or missing, so say so.
if response.stop_reason != "end_turn":
    print(f"[stopped early: stop_reason={response.stop_reason}]")

for block in response.content:
    if block.type == "text":
        print(block.text)
