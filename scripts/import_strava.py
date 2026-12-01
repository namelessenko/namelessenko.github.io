import argparse
import csv
import gzip
import json
import math
import xml.etree.ElementTree as ET

from pathlib import Path
from dateutil.parser import parse as parse_date

import gpxpy
from fitparse import FitFile


# --------------------------------------------------
# Configuration
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "_data" / "runs.json"

WIDTH = 130
HEIGHT = 100
PADDING = 8

RUN_TYPES = {
    "run",
    "trailrun",
    "trail run",
    "virtualrun",
    "virtual run",
}


# --------------------------------------------------
# 1. Read GPS coordinates
# --------------------------------------------------

def read_coordinates(path):

    # Handle compressed files, e.g. .fit.gz
    if path.suffix.lower() == ".gz":
        data = gzip.decompress(path.read_bytes())
        extension = Path(path.stem).suffix.lower()
    else:
        data = path.read_bytes()
        extension = path.suffix.lower()

    segments = []

    # GPX
    if extension == ".gpx":

        gpx = gpxpy.parse(data.decode("utf-8-sig"))

        for track in gpx.tracks:
            for segment in track.segments:

                segments.append([
                    (p.latitude, p.longitude)
                    for p in segment.points
                ])

    # FIT
    elif extension == ".fit":

        fit = FitFile(data)
        coordinates = []

        for record in fit.get_messages("record"):

            values = record.get_values()

            lat = values.get("position_lat")
            lon = values.get("position_long")

            if lat is not None and lon is not None:

                # Convert FIT semicircles to degrees
                lat *= 180 / 2**31
                lon *= 180 / 2**31

                coordinates.append((lat, lon))

        segments.append(coordinates)

    # TCX
    elif extension == ".tcx":

        root = ET.fromstring(data)

        for track in root.findall(".//{*}Track"):

            coordinates = []

            for position in track.findall(".//{*}Position"):

                lat = position.findtext("{*}LatitudeDegrees")
                lon = position.findtext("{*}LongitudeDegrees")

                if lat is not None and lon is not None:
                    coordinates.append((float(lat), float(lon)))

            segments.append(coordinates)

    else:
        raise ValueError(f"Unsupported format: {extension}")

    # Remove empty or invalid segments
    return [
        segment for segment in segments
        if len(segment) >= 2
    ]


# --------------------------------------------------
# 2. Convert GPS coordinates to SVG coordinates
# --------------------------------------------------

def generate_svg_path(segments):

    if not segments:
        return ""

    coordinates = [
        point
        for segment in segments
        for point in segment
    ]

    # Reference latitude and longitude
    lat0 = sum(lat for lat, lon in coordinates) / len(coordinates)
    lon0 = coordinates[0][1]

    # Correct longitude distortion
    cos_lat = math.cos(math.radians(lat0))

    projected = [
        [
            (
                (lon - lon0) * cos_lat,
                -(lat - lat0)
            )
            for lat, lon in segment
        ]
        for segment in segments
    ]

    points = [
        point
        for segment in projected
        for point in segment
    ]

    xmin = min(x for x, y in points)
    xmax = max(x for x, y in points)

    ymin = min(y for x, y in points)
    ymax = max(y for x, y in points)

    dx = xmax - xmin
    dy = ymax - ymin

    if dx == 0 and dy == 0:
        return ""

    # Preserve the route's aspect ratio
    scale = min(
        (WIDTH - 2 * PADDING) / max(dx, 1e-12),
        (HEIGHT - 2 * PADDING) / max(dy, 1e-12)
    )

    # Center the route inside the SVG canvas
    offset_x = (WIDTH - dx * scale) / 2
    offset_y = (HEIGHT - dy * scale) / 2

    commands = []

    for segment in projected:

        for i, (x, y) in enumerate(segment):

            x = (x - xmin) * scale + offset_x
            y = (y - ymin) * scale + offset_y

            command = "M" if i == 0 else "L"

            commands.append(f"{command}{x:.2f} {y:.2f}")

    return " ".join(commands)


# --------------------------------------------------
# 3. Process one activity
# --------------------------------------------------

def process_activity(row, archive):

    activity_type = row["Activity Type"].strip().lower()

    if activity_type not in RUN_TYPES:
        return None

    activity_id = row["Activity ID"]

    date = parse_date(row["Activity Date"]).date().isoformat()

    # Distance: meters -> kilometers
    distance_m = float(row["Distance"])
    distance = distance_m / 1000

    # Average speed: m/s -> km/h
    average_speed = row.get("Average Speed")

    if average_speed:
        speed = float(average_speed) * 3.6
    else:
        moving_time = float(row["Moving Time"])

        speed = (
            distance_m / moving_time * 3.6
            if moving_time > 0 else None
        )

    # Generate route if a GPS recording exists
    route = ""
    filename = row.get("Filename", "").strip()

    if filename:

        try:
            coordinates = read_coordinates(archive / filename)
            route = generate_svg_path(coordinates)

        except Exception as error:
            print(f"Route unavailable for {activity_id}: {error}")

    return {
        "id": activity_id,
        "date": date,
        "distance": round(distance, 2),
        "speed": round(speed, 2) if speed is not None else None,
        "route": route
    }


# --------------------------------------------------
# 4. Read the Strava archive
# --------------------------------------------------

def load_activities(archive):

    runs = {}

    with (archive / "activities.csv").open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        # Standard Strava exports contain two Distance
        # columns. DictReader retains the last (meters).
        if reader.fieldnames.count("Distance") < 2:
            raise ValueError(
                "Unexpected CSV format. Check distance units."
            )

        for row in reader:

            try:
                run = process_activity(row, archive)

                if run is not None:
                    runs[run["id"]] = run

                    print(
                        f'{run["date"]}: '
                        f'{run["distance"]} km'
                    )

            except Exception as error:
                print(f'Skipped {row.get("Activity ID")}: {error}')

    # Newest activities first
    return sorted(
        runs.values(),
        key=lambda run: run["date"],
        reverse=True
    )


# --------------------------------------------------
# 5. Save JSON
# --------------------------------------------------

def save_runs(runs):

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT.open("w", encoding="utf-8") as file:

        json.dump(
            runs,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )

    print(f"\nSaved {len(runs)} activities to {OUTPUT}")


# --------------------------------------------------
# 6. Main
# --------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="Import Strava activities into Jekyll"
    )

    parser.add_argument(
        "archive",
        type=Path,
        help="Path to the extracted Strava archive"
    )

    args = parser.parse_args()

    runs = load_activities(args.archive)

    if runs:
        save_runs(runs)
    else:
        print("No running activities found. Output unchanged.")


if __name__ == "__main__":
    main()
