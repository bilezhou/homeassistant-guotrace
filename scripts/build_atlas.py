"""Offline physical basemap. Build only, no GIS packages needed on Home Assistant.

Run with the Natural Earth 10m physical ZIPs (land, lakes and rivers_lake_centerlines)
and 88250/city-geo data.json and LICENSE in the source directory. Uses pyshp 3 and
Shapely 2. The resulting map represents approximate cities, never street addresses.
"""

import json
from math import asinh, degrees, radians, tan
from pathlib import Path
import sys


def project(x, y):
    return [round(x * 100), -round(degrees(asinh(tan(radians(y)))) * 100)]


def paths(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == "Polygon":
        if geometry.area < 0.002:
            return
        yield from paths(geometry.exterior)
        for ring in geometry.interiors:
            yield from paths(ring)
    elif geometry.geom_type in ("LineString", "LinearRing"):
        points = [project(x, y) for x, y in geometry.coords]
        if len(points) > 1:
            yield "M" + " ".join(f"{x},{y}" for x, y in points) + ("Z" if geometry.is_ring else "")
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from paths(part)


def physical(directory, name):
    import shapefile
    from shapely.geometry import box, shape

    frame = box(45, -3, 164, 65)
    parts = []
    with shapefile.Reader(str(directory / (name + ".zip"))) as dataset:
        for row in dataset.iterShapes(bbox=frame.bounds):
            geom = shape(row.__geo_interface__)
            if not geom.is_valid:
                geom = geom.buffer(0)
            clipped = geom.intersection(frame)
            parts.extend(paths(clipped.simplify(0.020)))
    return "".join(parts)


def cities(directory):
    out = {}
    for row in json.loads((directory / "data.json").read_text(encoding="utf-8")):
        city = row["area"] or row["city"]
        if city == "市辖区":
            city = row["province"]
        minor = bool(row["area"])
        if not city.endswith(("市", "地区", "自治州", "盟")) or (minor and not city.endswith("市")):
            continue
        if not row["lng"] or not row["lat"]:
            continue
        x, y = float(row["lng"]), float(row["lat"])
        if 73 <= x <= 135 and 15 <= y <= 54:
            label = city.removesuffix("市").removesuffix("地区")
            if not minor or label not in out:
                out[label] = [*project(x, y), int(minor)]
    return out


def main(directory):
    target = Path(__file__).resolve().parents[1] / "custom_components/guotrace/frontend"
    atlas = {
        "source": "Natural Earth 1:10m · 88250/city-geo (MulanPSL-2.0, see atlas-license.txt)",
        "cities": cities(directory),
        "land": physical(directory, "land"),
        "lakes": physical(directory, "lakes"),
        "rivers": physical(directory, "rivers_lake_centerlines"),
    }
    assert len(atlas["cities"]) > 600 and all(atlas[k] for k in ("land", "rivers", "lakes"))
    (target / "atlas-license.txt").write_text(
        (directory / "LICENSE").read_text(encoding="utf-8"), encoding="utf-8", newline="\n"
    )
    (target / "guotrace-atlas.json").write_text(
        json.dumps(atlas, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
