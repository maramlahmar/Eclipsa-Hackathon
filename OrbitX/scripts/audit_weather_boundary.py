from pathlib import Path
import pandas as pd
import numpy as np

BASE = Path(
    "data/02_PROCESSED_DATA/ORGANIZER/"
    "TRACK2_EARTHWATCH"
)

firms = pd.read_csv(
    BASE / "firms_thermal_detections_normalized.csv"
)

wind = pd.read_csv(
    BASE / "wind_terrain_grid_normalized.csv"
)

MAX_DISTANCE = 120.0
MAX_TIME = 1.0

# ==========================================
# 1. PREPARE DATA
# ==========================================

firms["acq_datetime_utc"] = pd.to_datetime(
    firms["acq_datetime_utc"],
    utc=True,
    errors="coerce"
)

wind["timestamp_utc"] = pd.to_datetime(
    wind["timestamp_utc"],
    utc=True,
    errors="coerce"
)

for col in ["latitude", "longitude"]:
    firms[col] = pd.to_numeric(firms[col], errors="coerce")
    wind[col] = pd.to_numeric(wind[col], errors="coerce")

valid_flag = (
    firms["is_valid"].astype(str).str.lower()
    .isin(["true", "1", "yes"])
)

firms = firms[
    valid_flag
    & firms["latitude"].between(-90, 90)
    & firms["longitude"].between(-180, 180)
    & firms["acq_datetime_utc"].notna()
].copy().reset_index(drop=True)

wind_flag = (
    wind["is_valid"].astype(str).str.lower()
    .isin(["true", "1", "yes"])
)

wind = wind[
    wind_flag
    & wind["timestamp_utc"].notna()
].copy()

print("\n========== INPUT SUMMARY ==========")
print("Valid FIRMS detections:", len(firms))
print("Weather records:", len(wind))

# ==========================================
# 2. IDENTIFY UNIQUE WEATHER NODES
# ==========================================

nodes = (
    wind.groupby("grid_id")
    .agg(
        latitude=("latitude", "first"),
        longitude=("longitude", "first")
    )
    .reset_index()
)

node_ids = nodes["grid_id"].tolist()

node_lookup = {
    grid_id: i for i, grid_id in enumerate(node_ids)
}

node_lat = nodes["latitude"].to_numpy(dtype=float)
node_lon = nodes["longitude"].to_numpy(dtype=float)

print("Unique weather nodes:", len(nodes))

# ==========================================
# 3. IDENTIFY CONFLICTING WEATHER RECORDS
# ==========================================

comparison_columns = [
    "latitude",
    "longitude",
    "wind_speed_kmh",
    "wind_bearing_deg",
    "terrain_slope_deg",
    "fuel_dryness_index"
]

records = []

for (grid, timestamp), group in wind.groupby(
    ["grid_id", "timestamp_utc"],
    sort=False
):

    conflicting = any(
        group[col].nunique(dropna=False) > 1
        for col in comparison_columns
    )

    first = group.iloc[0]

    records.append({
        "grid_id": grid,
        "timestamp": timestamp,
        "node_index": node_lookup[grid],
        "latitude": float(first["latitude"]),
        "longitude": float(first["longitude"]),
        "ambiguous": conflicting
    })

groups = pd.DataFrame(records)

print("\n========== WEATHER AMBIGUITY ==========")
print("Unique grid/time groups:", len(groups))
print("Conflicting groups:", int(groups["ambiguous"].sum()))

# ==========================================
# 4. BUILD TIME INDEX
# ==========================================

groups_by_time = {}

for timestamp, group in groups.groupby("timestamp", sort=True):

    groups_by_time[timestamp] = {
        "indices": group["node_index"].to_numpy(dtype=int),
        "ambiguous": group["ambiguous"].to_numpy(dtype=bool)
    }

time_keys = sorted(groups_by_time.keys())

time_ns = pd.DatetimeIndex(time_keys).asi8

# ==========================================
# 5. HAVERSINE DISTANCE MATRIX
# ==========================================

def haversine_matrix(lat1, lon1, lat2, lon2):

    radius = 6371.0088

    lat1 = np.radians(lat1)[:, None]
    lon1 = np.radians(lon1)[:, None]

    lat2 = np.radians(lat2)[None, :]
    lon2 = np.radians(lon2)[None, :]

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        np.sin(dlat / 2) ** 2
        + np.cos(lat1) * np.cos(lat2)
        * np.sin(dlon / 2) ** 2
    )

    return 2 * radius * np.arcsin(
        np.sqrt(np.clip(a, 0, 1))
    )

det_lat = firms["latitude"].to_numpy(dtype=float)
det_lon = firms["longitude"].to_numpy(dtype=float)

distances = haversine_matrix(
    det_lat,
    det_lon,
    node_lat,
    node_lon
)

nearest_indices = distances.argmin(axis=1)

nearest_distances = distances[
    np.arange(len(firms)),
    nearest_indices
]

nearest_ids = np.array(node_ids)[nearest_indices]

# ==========================================
# 6. GEOGRAPHIC BOUNDARY AUDIT
# ==========================================

min_lat, max_lat = node_lat.min(), node_lat.max()
min_lon, max_lon = node_lon.min(), node_lon.max()

inside_bbox = (
    (det_lat >= min_lat)
    & (det_lat <= max_lat)
    & (det_lon >= min_lon)
    & (det_lon <= max_lon)
)

print("\n========== SPATIAL COVERAGE ==========")

print("Bounding box:", min_lat, max_lat, min_lon, max_lon)
print("Inside bounding box:", int(inside_bbox.sum()))
print("Outside bounding box:", int((~inside_bbox).sum()))

print("\nNearest node distances:")

for q in [0, 25, 50, 75, 90, 95, 99, 100]:

    print(
        f"P{q}: "
        f"{np.percentile(nearest_distances, q):.3f} km"
    )

print("\nDistance thresholds:")

for threshold in [50, 100, 120]:

    count = int((nearest_distances <= threshold).sum())

    print(
        f"Within {threshold} km: {count} "
        f"({100 * count / len(firms):.2f}%)"
    )

# ==========================================
# 7. MATCH WITHOUT BOUNDING-BOX REJECTION
# ==========================================

statuses = []
matched_distances = []
matched_times = []

examples = []

one_hour_ns = int(MAX_TIME * 3600 * 1e9)

detection_ns = pd.DatetimeIndex(
    firms["acq_datetime_utc"]
).asi8

for i in range(len(firms)):

    current_ns = detection_ns[i]

    left = np.searchsorted(
        time_ns,
        current_ns - one_hour_ns,
        side="left"
    )

    right = np.searchsorted(
        time_ns,
        current_ns + one_hour_ns,
        side="right"
    )

    best_valid = np.inf
    best_ambiguous = np.inf

    best_distance = None
    best_time_delta = None

    for time_index in range(left, right):

        timestamp = time_keys[time_index]

        entry = groups_by_time[timestamp]

        indices = entry["indices"]
        ambiguous = entry["ambiguous"]

        candidate_distances = distances[i, indices]

        eligible = candidate_distances <= MAX_DISTANCE

        if not eligible.any():
            continue

        time_delta = abs(
            time_ns[time_index] - current_ns
        ) / 3.6e12

        scores = (
            candidate_distances[eligible] / MAX_DISTANCE
            + time_delta / MAX_TIME
        )

        candidate_ambiguity = ambiguous[eligible]

        if (~candidate_ambiguity).any():

            valid_scores = scores[~candidate_ambiguity]

            local_index = int(np.argmin(valid_scores))

            if valid_scores[local_index] < best_valid:

                best_valid = float(valid_scores[local_index])

                eligible_distances = candidate_distances[eligible]
                eligible_valid_distances = eligible_distances[
                    ~candidate_ambiguity
                ]

                best_distance = float(
                    eligible_valid_distances[local_index]
                )

                best_time_delta = float(time_delta)

        if candidate_ambiguity.any():

            ambiguous_scores = scores[candidate_ambiguity]

            best_ambiguous = min(
                best_ambiguous,
                float(ambiguous_scores.min())
            )

    if (
        best_ambiguous < np.inf
        and best_ambiguous <= best_valid + 1e-12
    ):

        status = "ambiguous_data"

        if len(examples) < 10:
            examples.append({
                "detection_id": str(
                    firms.iloc[i]["detection_id"]
                ),
                "nearest_grid": str(nearest_ids[i]),
                "nearest_distance_km": round(
                    float(nearest_distances[i]), 3
                )
            })

    elif best_valid < np.inf:

        status = "matched"
        matched_distances.append(best_distance)
        matched_times.append(best_time_delta)

    elif nearest_distances[i] <= MAX_DISTANCE:

        status = "time_unavailable"

    else:

        status = "out_of_coverage"

    statuses.append(status)

# ==========================================
# 8. FINAL RESULTS
# ==========================================

result = firms[
    ["detection_id", "latitude", "longitude"]
].copy()

result["inside_bbox"] = inside_bbox
result["nearest_grid"] = nearest_ids
result["nearest_distance_km"] = nearest_distances
result["weather_status_without_bbox_gate"] = statuses

print("\n========== BOUNDARY AUDIT ==========")

print("Total detections:", len(result))

print("\nMatching status WITHOUT bounding-box rejection:")

counts = result[
    "weather_status_without_bbox_gate"
].value_counts()

for status in [
    "matched",
    "ambiguous_data",
    "time_unavailable",
    "out_of_coverage"
]:

    count = int(counts.get(status, 0))

    print(
        f"{status}: {count} "
        f"({100 * count / len(result):.2f}%)"
    )

print("\nStatus by bounding-box membership:")

print(pd.crosstab(
    result["inside_bbox"],
    result["weather_status_without_bbox_gate"]
))

outside_near = result[
    (~result["inside_bbox"])
    & (result["nearest_distance_km"] <= MAX_DISTANCE)
]

print("\n========== OUTSIDE BOUNDARY ==========")

print("Outside bbox but within 120 km:", len(outside_near))

print(
    outside_near[
        "weather_status_without_bbox_gate"
    ].value_counts()
)

print("\n========== MATCHED OBSERVATIONS ==========")

if matched_distances:

    print(
        "Median distance:",
        round(float(np.median(matched_distances)), 3)
    )

    print(
        "Maximum distance:",
        round(float(np.max(matched_distances)), 3)
    )

    print(
        "Median time difference:",
        round(float(np.median(matched_times)), 3)
    )

print("\n========== AMBIGUOUS EXAMPLES ==========")

for item in examples:
    print(item)

print("\n========== AUDIT COMPLETED ==========")
print("No source data was modified.")
