"""Download everything a course's real terrain needs, once, given its latitude and longitude.

    python course_data.py --folder DIR --lat 40.115 --lon -83.026 --round ROUND.dat [--gkd COURSE.GKD]
    python course_data.py --folder DIR --lat 40.115 --lon -83.026 --download-only

Works through these in order and caches each in DIR, so a course only downloads once. Anything that
fails is skipped and tried again next time, and the page is simply built with whatever worked:

  map        OpenStreetMap's fairways, greens, bunkers, water and so on, worldwide
  elevation  public USGS lidar where a survey covers the course (the US and its territories);
             otherwise 5 m worldwide terrain tiles
  alignment  where the course sits on that elevation, checked against where the balls landed. A
             result that doesn't hold up is thrown away, so a page never shows the wrong terrain
  trees      from the lidar point cloud, or else from Meta and WRI's worldwide 1 m canopy height map

The results are listed in DIR/source.json, which retrace.py reads.

--download-only gets the map and the elevation while a round is still being played, so less is left to do
when it ends. It runs in Windows' background mode, so the game comes first for the processor, the disk and
memory. It decides nothing: the elevation is kept aside until a finished round can check it, as a few
holes' worth of shots might not be enough to accept good lidar.
"""
import argparse, concurrent.futures as cf, io, json, math, os, re, subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
UA = {"User-Agent": "retrace/0.1 (golf replay viewer)"}
USGS_INDEX = "https://raw.githubusercontent.com/hobuinc/usgs-lidar/master/boundaries/resources.geojson"
TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
HALF_WIDTH, HALF_HEIGHT = 2600, 2000       # metres of terrain tiles around the course point
LIDAR_MAP_FIT = 3.0                        # metres: how far off the lidar ground the balls can be, placed from the map
MAX_SURVEYS = 2                            # surveys to try before moving on to the terrain tiles
LIDAR_CREDIT = "public USGS lidar"
TILES_CREDIT = "Mapzen terrain tiles"
LIDAR_TREES_CREDIT = "the lidar point cloud"
CANOPY_CREDIT = "Meta and WRI's canopy height map (CC BY 4.0)"
BACKGROUND = False                         # set by --download-only, and passed on to the scripts it runs


def get(url, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(2 * (k + 1))


def background_mode():
    """Lowest priority for the processor, the disk and memory, so a round being played isn't disturbed."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00100000)  # PROCESS_MODE_BACKGROUND_BEGIN


def run(script, *args):
    """Run one of the project's scripts, returning True if it worked."""
    done = subprocess.run([sys.executable, str(HERE / script)] + [str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=dict(os.environ, RETRACE_BACKGROUND="1") if BACKGROUND else None)
    for line in done.stdout.strip().splitlines()[-4:]:
        print(f"  {line}", flush=True)
    if done.returncode:
        print(f"  {script} failed: " + " | ".join(done.stderr.strip().splitlines()[-3:]), flush=True)
    return done.returncode == 0


# ---------------------------------------------------------------- elevation
def surveys_at(lat, lon, cache):
    """USGS surveys covering this point, newest first. Only downloads the list for places it could cover."""
    if not (13 <= lat <= 72 and (-180 <= lon <= -60 or 144 <= lon <= 146)):
        return []
    import shapely
    from shapely.geometry import shape
    if not cache.exists() or time.time() - cache.stat().st_mtime > 30 * 86400:
        cache.write_bytes(get(USGS_INDEX))
    found, here = [], shapely.points(lon, lat)
    for f in json.loads(cache.read_text(encoding="utf-8"))["features"]:
        if shape(f["geometry"]).contains(here):
            p = f["properties"]
            years = [int(y) for y in re.findall(r"(?:19|20)\d\d", p["name"])]
            found.append((max(years, default=0), p.get("count", 0), p["url"].rsplit("/ept.json", 1)[0]))
    return [u for _, _, u in sorted(found, reverse=True)]


def tiles_dem(lat, lon, path, z=15, res=5.0):
    """A GeoTIFF of worldwide terrain tiles around the course, in UTM metres."""
    import numpy as np, rasterio
    from PIL import Image
    from pyproj import Transformer
    from rasterio.enums import Resampling
    from rasterio.transform import from_origin
    from rasterio.warp import reproject
    zone = int((lon + 180) // 6) + 1
    utm = f"EPSG:{32600 + zone if lat >= 0 else 32700 + zone}"
    cx, cy = Transformer.from_crs("EPSG:4326", utm, always_xy=True).transform(lon, lat)
    lons, lats = Transformer.from_crs(utm, "EPSG:4326", always_xy=True).transform(
        [cx - HALF_WIDTH, cx + HALF_WIDTH, cx - HALF_WIDTH, cx + HALF_WIDTH], [cy - HALF_HEIGHT, cy - HALF_HEIGHT, cy + HALF_HEIGHT, cy + HALF_HEIGHT])
    n = 2 ** z
    tile_x = lambda lo: int((lo + 180) / 360 * n)
    tile_y = lambda la: int((1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * n)
    x0, x1, y0, y1 = tile_x(min(lons)), tile_x(max(lons)), tile_y(max(lats)), tile_y(min(lats))
    M = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), np.float32)

    def fetch(xy):
        x, y = xy
        a = np.asarray(Image.open(io.BytesIO(get(TILES.format(z=z, x=x, y=y)))).convert("RGB"), np.float32)
        M[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
    with cf.ThreadPoolExecutor(8) as ex:
        list(ex.map(fetch, [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]))
    world = 2 * math.pi * 6378137
    src_tr = from_origin(-world / 2 + x0 * world / n, world / 2 - y0 * world / n, world / n / 256, world / n / 256)
    w, h = int(2 * HALF_WIDTH / res), int(2 * HALF_HEIGHT / res)
    Z = np.zeros((h, w), np.float32)
    tr = from_origin(cx - HALF_WIDTH, cy + HALF_HEIGHT, res, res)
    reproject(M, Z, src_transform=src_tr, src_crs="EPSG:3857", dst_transform=tr, dst_crs=utm, resampling=Resampling.bilinear)
    Z[Z < -6] = -999999.0    # the sea floor: treat it as sea, as lidar does, while keeping low-lying land
    with rasterio.open(path, "w", driver="GTiff", width=w, height=h, count=1, dtype="float32", crs=utm, transform=tr, nodata=-999999.0, compress="deflate", predictor=3) as d:
        d.write(Z, 1)


def alignment_holds(path, state=None, heights=False):
    """Whether a solved alignment agrees with where the balls landed. The reason goes in state["alignment"].
    With heights, a course placed by its greens must also sit on the ground, as lidar has to: a survey with
    no ground under the course would otherwise be kept, and the page drawn flat."""
    al = json.loads(Path(path).read_text(encoding="utf-8"))
    q = al.get("quality") or {}
    ball = (al.get("fit", {}).get("ball") or {}).get("median_abs_m", 99)
    if q.get("greenLies", 0) >= 3:
        verdict = q["greenInside"] >= 0.5
        why = f"{q['greenInside'] * 100:.0f}% of green lies on a mapped green"
        if heights and ball > LIDAR_MAP_FIT:
            verdict = False
            why += f", but the balls are {'not on this ground' if ball >= 99 else f'within {ball:.2f} m of the ground'}"
    elif "greenLies" in q:
        verdict, why = al["coarseSpread"] <= 3.0, f"height spread {al['coarseSpread']:.2f} m"
    else:
        verdict, why = ball <= 0.5, f"balls within {ball:.2f} m of the ground"
    print(f"  alignment {'accepted' if verdict else 'rejected'}: {why}", flush=True)
    if state is not None:
        state["alignment"] = f"{'accepted' if verdict else 'rejected'}: {why}"
    return verdict


def golf_features(path):
    """How many golf features (greens, fairways, the course outline...) the downloaded map has."""
    try:
        els = json.loads(Path(path).read_text(encoding="utf-8"))["elements"]
    except (OSError, ValueError, KeyError):
        return None
    return sum(1 for e in els if "golf" in e.get("tags", {}) or e.get("tags", {}).get("leisure") == "golf_course")


CACHED = ["osm_golf.json", "osm_cover.json", "osm_shift.json", "shift.json", "elevation.tif", "tiles.tif", "align.json",
          "trees.json", "buildings.json"]


def moved(state, lat, lon, d):
    """Whether what's downloaded here was for somewhere else, as when a wrong course location is corrected."""
    where = state.get("where")
    if where:
        dy = (where[0] - lat) * 111320
        dx = (where[1] - lon) * 111320 * math.cos(math.radians(lat))
        return math.hypot(dx, dy) > 300
    # downloaded before locations were recorded: only a map with no golf on it suggests the wrong place
    return bool(state.get("map")) and golf_features(d / "osm_golf.json") == 0


FOUND = "found.json"   # where a lookup put a course that has no location; retrace.py reads it too
LOOK_AGAIN_DAYS = 7      # a course that wasn't found is looked for again after this, in case someone maps it


def find_location(d, name, town):
    """A course's (lat, lon) from OpenStreetMap by name and town, kept in found.json; None if it isn't found."""
    f = d / FOUND
    try:
        found = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        found = {}
    if found.get("lat") is not None and found.get("query") == [name, town]:
        return found["lat"], found["lon"]
    import find_course
    # "not found" is remembered for a while, unless the finder has got better since
    if (found.get("query") == [name, town] and found.get("finder") == find_course.VERSION
            and time.time() - found.get("when", 0) < LOOK_AGAIN_DAYS * 86400):
        print(f"{name} wasn't found on OpenStreetMap near {town} when it was last looked for, so there's no map or real terrain", flush=True)
        return None
    print(f"its course file has no location, so looking for \"{name}\" near \"{town}\" on OpenStreetMap", flush=True)
    try:
        hit = find_course.find(name, town, say=lambda s: print(s, flush=True))
    except Exception as e:   # no answer from the server: try again next time, rather than remembering "not found"
        print(f"  couldn't look it up ({str(e)[:200]}); it's tried again with the next round", flush=True)
        return None
    found = {"query": [name, town], "when": time.time(), "finder": find_course.VERSION}
    if hit:
        found.update(lat=hit[0], lon=hit[1], name=hit[2])
        print(f"  found {hit[2]} at {hit[0]:.5f}, {hit[1]:.5f}", flush=True)
    tmp = d / (FOUND + ".tmp")
    tmp.write_text(json.dumps(found, indent=1), encoding="utf-8")
    os.replace(tmp, f)
    return (hit[0], hit[1]) if hit else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", required=True, type=Path)
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--find", nargs=2, metavar=("NAME", "TOWN"), help="no location: look the course up on OpenStreetMap by name and town")
    ap.add_argument("--round")
    ap.add_argument("--gkd", default="-")
    ap.add_argument("--no-lidar", action="store_true", help="use the worldwide sources even where lidar exists")
    ap.add_argument("--download-only", action="store_true", help="download the map and elevation in the background, but decide nothing")
    a = ap.parse_args()
    if not (a.round or a.download_only):
        ap.error("give --round, or --download-only")
    if a.download_only:
        global BACKGROUND
        BACKGROUND = True
        background_mode()
    d = a.folder
    d.mkdir(parents=True, exist_ok=True)
    if a.lat is None or a.lon is None:
        if not a.find:
            ap.error("give --lat and --lon, or --find")
        where = find_location(d, *a.find)
        if not where:
            return
        a.lat, a.lon = where
    state_file = d / "source.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    if state and moved(state, a.lat, a.lon, d):
        if state.get("where"):
            print(f"the course's location is now {a.lat:.5f}, {a.lon:.5f}, so its map and terrain are downloaded again", flush=True)
        else:
            print("the map downloaded earlier has no golf on it, so in case the course's location has been corrected, "
                  "its map and terrain are downloaded again", flush=True)
        for f in CACHED + [p.name for p in d.glob("lidar-*.tif")]:
            (d / f).unlink(missing_ok=True)
        state = {}
    state["where"] = [a.lat, a.lon]

    def save():
        tmp = d / "source.json.tmp"
        tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
        os.replace(tmp, state_file)

    # the map comes first, because the worldwide alignment uses it
    osm = [d / "osm_golf.json", d / "osm_cover.json"]
    if not state.get("map"):
        print("downloading the OpenStreetMap data", flush=True)
        if run("fetch_osm.py", "--lat", a.lat, "--lon", a.lon, "--out", d / "osm"):
            state["map"] = True
            save()
    have_map = bool(state.get("map"))
    if have_map:
        state["golf"] = golf_features(osm[0])
        save()

    dem, align = d / "elevation.tif", d / "align.json"
    tiles_file = d / "tiles.tif"                   # downloaded ahead, not yet checked
    lidar_file = lambda url: d / f"lidar-{re.sub(r'[^A-Za-z0-9_-]+', '-', url.rstrip('/').rsplit('/', 1)[-1])}.tif"

    def find_surveys():
        if a.no_lidar:
            return []
        try:
            return surveys_at(a.lat, a.lon, d.parent / "usgs_surveys.json")
        except Exception as e:
            print(f"  couldn't read the list of lidar surveys: {e}", flush=True)
            return []

    if a.download_only:
        if not state.get("elevation"):
            surveys = find_surveys()
            for url in surveys[:MAX_SURVEYS]:
                if not lidar_file(url).exists():
                    print(f"reading lidar ground from {url}", flush=True)
                    part = d / (lidar_file(url).stem + ".part.tif")
                    if run("lidar_trees.py", "--make-dem", part, "--lat", a.lat, "--lon", a.lon, "--ept", url):
                        os.replace(part, lidar_file(url))
            if not surveys and not tiles_file.exists():
                print("downloading worldwide terrain tiles", flush=True)
                try:
                    tiles_dem(a.lat, a.lon, d / "tiles.part.tif")
                    os.replace(d / "tiles.part.tif", tiles_file)
                except Exception as e:
                    print(f"  terrain tiles failed: {e}", flush=True)
        return

    def try_alignment(rigid):
        # lidar has to fit the balls' heights too; the coarse terrain tiles only need the course in the right place
        if line_up(["--rigid"] + ([f"--osm={p}" for p in osm] if have_map else []) if rigid else []):
            return True
        # the heights alone couldn't place it (flat ground, or a course built turned from north): try the map
        if have_map and state.get("golf"):
            why = state.get("alignment")
            print("placing the course from the map instead", flush=True)
            if line_up(["--map"] + [f"--osm={p}" for p in osm], heights=not rigid):
                return True
            state["alignment"] = f"{why}; from the map, {state.get('alignment')}"
        return False

    def line_up(extra, heights=False):
        align.unlink(missing_ok=True)
        if not run("align_lidar.py", a.round, a.gkd, align, dem, *extra):
            state["alignment"] = "failed: align_lidar.py stopped with an error"
            return False
        return alignment_holds(align, state, heights)

    if state.get("elevation") == "tiles" and not state.get("aligned") and state.get("surveys") and have_map and state.get("golf")             and not state.get("lidar_from_map"):
        # lidar here was turned down before the map could place a course; it gets one more try now that it can
        print("trying the lidar again, now that the map can place the course", flush=True)
        state["lidar_from_map"] = True
        state.pop("elevation", None)
        save()

    if state.get("elevation") and not state.get("aligned"):
        # the elevation is here but no alignment has held up yet: this round may have more to go on
        print("trying the alignment again", flush=True)
        state["aligned"] = try_alignment(state["elevation"] == "tiles")
        save()

    if not state.get("elevation"):
        surveys = find_surveys()
        print(f"lidar surveys here: {len(surveys)}", flush=True)
        state["surveys"] = len(surveys)
        for url in surveys[:MAX_SURVEYS]:
            dem.unlink(missing_ok=True)
            if lidar_file(url).exists():
                print(f"using the lidar ground read earlier from {url}", flush=True)
                os.replace(lidar_file(url), dem)
                made = True
            else:
                print(f"reading lidar ground from {url}", flush=True)
                made = run("lidar_trees.py", "--make-dem", dem, "--lat", a.lat, "--lon", a.lon, "--ept", url)
            if made and try_alignment(False):
                state.update(elevation="lidar", survey=url, aligned=True, credit=LIDAR_CREDIT)
                save()
                break
        if not state.get("elevation"):
            try:
                if tiles_file.exists():
                    os.replace(tiles_file, dem)
                else:
                    print("downloading worldwide terrain tiles", flush=True)
                    tiles_dem(a.lat, a.lon, dem)
                state.update(elevation="tiles", credit=TILES_CREDIT, aligned=try_alignment(True))
                state.pop("elevation_problem", None)
                save()
            except Exception as e:
                print(f"  terrain tiles failed: {e}", flush=True)
                state["elevation_problem"] = f"terrain tiles failed: {e}"[:300]
                save()

    lidar = state.get("elevation") == "lidar"
    if state.get("aligned") and (not state.get("trees") or (lidar and have_map and not state.get("buildings"))):
        print("finding the trees and measuring the buildings", flush=True)
        trees = d / "trees.json"
        source = ["--ept", state["survey"]] if lidar else ["--canopy"]
        extra = sum((["--osm", p] for p in osm), []) if have_map else []
        if lidar and have_map:
            extra += ["--buildings-out", d / "buildings.json"]
        if run("lidar_trees.py", "--dem", dem, "--align", align, "--out", trees, *source, *extra):
            state["trees"] = LIDAR_TREES_CREDIT if lidar else CANOPY_CREDIT
            state["buildings"] = lidar and have_map
            save()
        else:
            print("  no trees this time; they're tried again next round", flush=True)
    save()


if __name__ == "__main__":
    main()
