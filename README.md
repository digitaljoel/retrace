# Retrace

Relive your GSPro rounds. Retrace runs quietly on your GSPro PC, and when you finish a round it builds a
3D replay you can open in any browser: every shot's flight and roll, hole by hole, with a scorecard, shot
data, a player switcher and a highlight reel of the round's best moments. Your rounds stay on your own PC, listed
on one page that opens in your browser. If you'd like to see them from anywhere, you can also put them in a cloud bucket.

Retrace is an independent community project, not made by or affiliated with GSPro. It's an early prototype,
so please open an issue if something doesn't work on your setup.

## Install

On the PC that runs GSPro:

1. On this project's [GitHub page](https://github.com/digitaljoel/retrace), click **Code > Download ZIP**.
2. Right-click the zip and choose **Extract All**.
3. Open the extracted folder and double-click **Install.bat**.

That's it. You don't need to install Python or have administrator rights, and the zip can be deleted afterwards.
Retrace takes about 400 MB, and setup needs an internet connection.

If Windows shows "Windows protected your PC", click **More info**, then **Run anyway**. Retrace isn't code-signed
yet, so Windows doesn't recognize it. You can read `install.ps1` first to see exactly what it does.

**Then play a round.** Retrace runs in the background and starts whenever you sign in. Shortly after you hole out
on the 18th, double-click **Retrace Rounds** on your desktop to see your rounds in your browser.

Retrace updates itself. Each time the watcher starts, usually when you sign in to Windows, it checks GitHub for a
newer version, installs it in the background and restarts; `update.log` in `C:\Users\<you>\Retrace` says how it
went. To turn that off, set `auto_update` to `false` (see Settings). To update right away, open a Command Prompt
and run the two lines below, or download the new zip and run **Install.bat** again. Your rounds and settings stay.

```
cd %LOCALAPPDATA%\Programs\Retrace
.venv\Scripts\python.exe retrace.py update
```

To remove Retrace, run
**Uninstall.bat** in `%LOCALAPPDATA%\Programs\Retrace`. That removes the whole folder, including your settings and
any cloud key in it. Your rounds stay in `C:\Users\<you>\Retrace` until you delete them.

Setup finds your GSPro courses on its own, even if GSPro isn't in the usual place. If it can't, it asks you for the
folder; you can also skip that and see the next section. Nothing else needs setting up; to change how Retrace
works, see [Settings](#settings).

## Where Retrace looks for GSPro

| What | Where it looks | To change it |
|---|---|---|
| The round file | `C:\Users\<you>\AppData\LocalLow\GSPro\GSPro\currentRound.dat`, then any `currentRound.dat` elsewhere in `LocalLow` | `retrace.py set round_file "D:/path/to/currentRound.dat"` |
| GSPro's courses | `C:\GSProV1\Core\GSP\Courses`, then the same path on your other hard drives, then the folders named in GSPro's log files, then a search of your hard drives lasting up to 30 seconds | `retrace.py find-courses "D:/path/to/Courses"` |
| Where pages go | `C:\Users\<you>\Retrace\rounds` | `retrace.py set output_dir "D:/path/to/Retrace"` |

`AppData` is a hidden folder. To find it, paste `%USERPROFILE%\AppData\LocalLow` into File Explorer's address
bar. If you moved your courses, the location is in GSPro under **Settings > Game > Course Folder**.

These are commands; see [Commands](#commands) for how to run them, or edit the settings file instead (see
[Settings](#settings)).

## Settings

Your settings are in `%LOCALAPPDATA%\Programs\Retrace\config.json`. Paste that into File Explorer's address bar
to open it, or open it in Notepad. You can edit it by hand, or use `retrace.py set SETTING VALUE`, which changes
the same file. Setup usually creates it when it finds your courses; if it isn't there, create it with Notepad.
Only the settings you change need to be in it, for example:

```json
{
  "courses_dir": "D:/gspro/Core/GSP/Courses",
  "publish_to": "gs://my-golf-replays-example",
  "idle_minutes": 45,
  "locations": {
    "Some_Course_GSP": "40.1608,-111.5121"
  },
  "clubs": {
    "9": "4 hybrid"
  }
}
```

| Setting | What it does | Default |
|---|---|---|
| `round_file` | GSPro's round file | found for you |
| `courses_dir` | GSPro's Courses folder | found for you |
| `output_dir` | Where your rounds, saved round files, course data and log go | `C:\Users\<you>\Retrace` |
| `publish_to` | A bucket to upload pages to, `gs://...` or `s3://...` (see below) | `""`, off |
| `quiet_seconds` | How long the round file must be unchanged after the 18th hole before the page is built | `60` |
| `idle_minutes` | How long a round of fewer holes must be left before it's built | `30` |
| `min_holes` | The fewest holes that get a page | `9` |
| `download_early` | Download a new course's map and elevation while its round is played | `true` |
| `auto_update` | When the watcher starts, install a newer Retrace from GitHub if there is one | `true` |
| `locations` | Latitude and longitude for courses whose course file has none or the wrong one, by course key | none |
| `clubs` | Names to show for GSPro's club numbers, by number (see below) | GSPro's usual bag |

It's JSON, so text goes in double quotes, and on/off settings are `true` or `false`. In folder paths, use forward
slashes (`D:/gspro/...`) or doubled backslashes (`D:\\gspro\\...`); a single backslash breaks the file. After
changing it, restart the watcher: run **Install.bat** again, or sign out of Windows and back in. Your settings
survive updates.

GSPro's round file records each shot's club only as a number. Retrace names them in GSPro's bag order: 0 driver,
1–6 the 2, 3, 4, 5, 7 and 9 woods, 7–12 the 2 to 7 hybrids, 13–21 the 1 to 9 irons, 22–25 the pitching, gap, sand
and lob wedges, and 26 the putter. If a page shows the wrong name for a club, or "Club 9" for one it doesn't know,
open a shot hit with it: its details show its "Club #". Then name it, for example `retrace.py set club.9 "4 hybrid"`
(an empty name removes it), and rebuild the round with `retrace.py build <round number>`.

## Compare rounds on the same course

Pick a course in the rounds list and tick two to four of its rounds (or press **Select all** or **Select latest 4**), then **Compare**. They open together on one
course, each in its own color and named by its date, with everyone's scores on the scorecard. Choose a round to see it
alone, or **All** for all of them.

If more than one person played in those rounds, untick anyone you don't want under **Players** before you press **Compare**,
say to see only your own rounds. Your choice is remembered in that browser, and the hole card has the same boxes to change
it while you watch.

- Pins move from day to day, so each round has its own flag in its color. Rounds that share a pin share the pole. While a shot
  replays, the flag it's going for stands out.
- If the rounds were played from different tees, each has its own tee markers, and the yardage shows the range.
- **Replay hole** plays them like a group: everyone tees off, then whoever is furthest from their own pin goes next.
- Turn on **Together** (or press T) to send every ball off at once: everyone's first shot, then everyone's second, and so
  on. It works with **Autoplay** too, and for the players in any round with more than one.
- Whoever holes out leaves the green: their marks there go and their flag fades until the hole is over.

The first time a Retrace with this feature updates the rounds list, it puts the current viewer into the pages you
already have. The rounds aren't rebuilt.

## Playback speed

The **Speed** slider on the hole card plays replays at 0.7×, 1×, 1.2×, 1.5× or 2×, and is remembered in that browser. It
sets the pace of the whole replay: the ball, the camera, the pauses between shots and the celebrations, in **Autoplay**
and **Highlights** too.

While a replay is running, hold **Space** to play at 2×, say for a ball that rolls a long way; let go and it's back at
the slider's speed. When nothing is playing, Space starts the hole's replay. Press **Esc** to stop one.

## How it knows a round is over

GSPro's round file doesn't say when a round has ended, so Retrace works it out. It builds the page when:

- all 18 holes are played, every player has holed out, and the file hasn't changed for **1 minute**;
- at least **9 holes** are played and the file hasn't changed for **30 minutes** (nine-hole rounds, and rounds
  you stopped early); or
- at least 9 holes are played and GSPro starts a new round.

GSPro starts the round file over with each new round, so Retrace saves a copy after every change, in
`C:\Users\<you>\Retrace\saved`. Going straight into another round can't lose the last one. If you pause for
more than 30 minutes mid-round, you'll get a page marked "thru 12", say, and it's rebuilt when you finish.

Rounds under 9 holes are saved but not built. To build one anyway, or to change the timings:

```powershell
.venv\Scripts\python.exe retrace.py build 131     # a saved round's number, or its file
.venv\Scripts\python.exe retrace.py set min_holes 6
.venv\Scripts\python.exe retrace.py set idle_minutes 60
.venv\Scripts\python.exe retrace.py set quiet_seconds 120
```

Builds run at low priority, so they shouldn't get in the way if you start another round right away.

## Optional: see your rounds from anywhere

This is an extra, and nothing is uploaded unless you set it up. Retrace can copy each new page and the rounds list to
a Google Cloud Storage or Amazon S3 bucket. Hosting pages this small costs little, usually pennies a month, but both
providers need an account with billing, and setup is more technical than the rest of Retrace.

> **A public bucket is public.** Anyone with the link can see the pages, which include the names and scores
> of everyone in the round. Ask your playing partners first. The pages also include tee-shot pictures from
> the course's files where they exist, so check you're happy to share those. Your saved round files, logs and
> settings are never uploaded.

Retrace uploads with your own `gcloud` or `aws` command-line tool, or, for Google Cloud, with a service account
key that you put in its folder (see below). Bucket names are shared worldwide, so pick your own in place of
`my-golf-replays-example`.

### Google Cloud Storage

There are two ways to let Retrace upload: the gcloud command-line tool, set up just below, or a key file, which
needs nothing installed on the GSPro PC (see **Uploading without gcloud**, after this).

With gcloud: install the [gcloud CLI](https://cloud.google.com/sdk/docs/install), run `gcloud auth login`, then:

```powershell
gcloud storage buckets create gs://my-golf-replays-example --location=us-central1 --uniform-bucket-level-access --public-access-prevention
.venv\Scripts\python.exe retrace.py set publish_to gs://my-golf-replays-example
.venv\Scripts\python.exe retrace.py publish
```

That bucket is private. You can look through it in the Google Cloud console. When you're ready to share it:

```powershell
gcloud storage buckets update gs://my-golf-replays-example --no-public-access-prevention
gcloud storage buckets add-iam-policy-binding gs://my-golf-replays-example --member=allUsers --role=roles/storage.objectViewer
```

Your rounds are then at `https://storage.googleapis.com/my-golf-replays-example/index.html`. To make it private
again, remove that access with `remove-iam-policy-binding` and the same two options, then run the first
command with `--public-access-prevention`.

**Uploading without gcloud.** A `gcloud auth login` sign-in expires, and the GSPro PC doesn't need gcloud at all if
you give Retrace a service account key instead. You can do all of this from any PC, in the
[Google Cloud console](https://console.cloud.google.com/):

1. **Cloud Storage > Buckets > Create.** Pick a name and a region, and leave **Enforce public access
   prevention** on for now. (Skip this if you made the bucket with gcloud above.)
2. **IAM & Admin > Service Accounts > Create service account.** Name it, say, `retrace-uploader`, and skip the
   optional role steps.
3. **Cloud Storage > Buckets >** your bucket **> Permissions > Grant access.** Paste the service account's email
   and pick **Storage Object Admin** (Retrace replaces pages, which Storage Object Creator can't do).
4. Open the service account, then **Keys > Add key > Create new key > JSON.**
5. Copy the downloaded file to the GSPro PC as `%LOCALAPPDATA%\Programs\Retrace\gcp-key.json`, next to
   `retrace.py`.
6. Set `publish_to` to your bucket, as `gs://your-bucket-name`, in the [settings file](#settings) or with
   `retrace.py set publish_to gs://your-bucket-name`, and restart the watcher.

To share the bucket, open its **Permissions** tab, turn off public access prevention, then **Grant access** to
`allUsers` with the **Storage Object Viewer** role.

Retrace uses `gcp-key.json` whenever it's there, and the key doesn't expire. `retrace.py check` says
"with gcp-key.json" under Publishing when the key works. Treat the file like a password: it can write to your
bucket, so don't email it or put it in a repository, and delete the copy in your Downloads folder. If it's ever
exposed, delete that key in the console and make a new one. Uninstalling removes it along with the rest of the
install folder.

### Amazon S3

Install the [AWS CLI](https://aws.amazon.com/cli/), run `aws configure`, then:

```powershell
aws s3 mb s3://my-golf-replays-example
.venv\Scripts\python.exe retrace.py set publish_to s3://my-golf-replays-example
.venv\Scripts\python.exe retrace.py publish
```

New S3 buckets are private. To share it, save this as `policy.json` with your bucket name in it:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::my-golf-replays-example/*"
  }]
}
```

```powershell
aws s3api delete-public-access-block --bucket my-golf-replays-example
aws s3api put-bucket-policy --bucket my-golf-replays-example --policy file://policy.json
```

Your rounds are then at `https://my-golf-replays-example.s3.<region>.amazonaws.com/index.html`, where `<region>` is
your bucket's region.

### After that

Restart your PC or the watcher, and new rounds upload themselves. If an upload fails, for example because the internet
is down, it tries again every 5 minutes. To put rounds in a folder, use `gs://my-golf-replays-example/golf`. Retrace
only adds and updates files: a page you delete from your PC stays in the bucket until you delete it there too.

## Commands

Most people won't need these. Open PowerShell and go to the Retrace folder, then start each with `.venv\Scripts\python.exe`:

```powershell
cd "$env:LOCALAPPDATA\Programs\Retrace"
.venv\Scripts\python.exe retrace.py check
```

To restart the watcher: `.venv\Scripts\python.exe retrace.py stop`, then `.venv\Scripts\pythonw.exe retrace.py watch`.

| Command | What it does |
|---|---|
| `retrace.py check` | Shows what was found and what's missing |
| `retrace.py watch` | Runs the watcher in this window, showing what it's doing (Ctrl+C to stop) |
| `retrace.py open` | Shows your rounds in your browser |
| `retrace.py stop` | Stops the background watcher |
| `retrace.py update` | Downloads the newest Retrace from GitHub and installs it, keeping your rounds and settings |
| `retrace.py startup on` / `off` | Starts the watcher when you sign in, or doesn't |
| `retrace.py build [ROUND] [--date YYYY-MM-DD]` | Builds one round now, finished or not: a saved round's number or file (default: the current round) |
| `retrace.py index` | Rebuilds the rounds list from the pages in the folder |
| `retrace.py publish` | Uploads anything new or changed |
| `retrace.py merge ROUND ROUND` | Joins two saved rounds into one page, such as when a restart made GSPro split a round in two |
| `retrace.py find-courses [FOLDER]` | Finds GSPro's courses if Retrace doesn't know where they are, or looks in the folder you give it, and remembers the result |
| `retrace.py set SETTING VALUE` | Changes a setting; settings are kept in `config.json` |

## Troubleshooting

**Nothing appears after a round.** Run `retrace.py check` and confirm the watcher is running and the round
file is found. Then read `C:\Users\<you>\Retrace\retrace.log`, which records every round seen, page built,
upload and error.

**Retrace stopped after you edited the settings.** A mistake in `config.json` stops Retrace, and
`retrace.log` (or `check`, or Install.bat) says which line is wrong and why. Fix it in Notepad, or delete the
file to go back to the defaults, then run **Install.bat** again.

**The round file isn't found, but you've played.** Search `LocalLow` for `currentRound.dat` and give Retrace
the path with `set round_file`.

**A round got split in two.** If your PC restarts mid-round, GSPro can carry on under a new round number. Join the
parts with `retrace.py merge 126 127`, using the numbers from `check` or the file names in `saved`. If a hole is in
both parts, the one that finished it is used.

**The page has few course details.** "No .GKD file" in `check` means Retrace couldn't find that course's folder,
so the page is built from shot data alone. Check `courses_dir`, then rebuild the round from `saved`.

**The page has no real terrain or map.** After each build, `retrace.log` says what the page got and, if
something is missing, why: no public lidar there, a download that failed (tried again next round), terrain that
didn't line up with your shots, a course file with no location that couldn't be looked up, or no golf course mapped at the course's location.
Those last two usually mean Retrace doesn't know where the course is, or the course file puts it in the wrong place. Find the course on a map, give Retrace its real location (see
**Real terrain, greens and trees** below), and rebuild with `retrace.py build <round number>`. Its map and terrain
are downloaded again for the new location.

**A build failed.** The reason is in `retrace.log`. A failed round is tried again if it changes or the watcher
restarts. Please include the error if you open an issue, but look it over first and leave out anything private.

**Setup failed.** The window says why. Check your internet connection and run **Install.bat** again; it's safe to
run more than once.

## Real terrain, greens and trees

You don't need to set anything up. The first time you play a real-world course, Retrace reads the course's
location from its course file and downloads what it needs, once per course. Later rounds there reuse it and build
in seconds. In the US that means reading about 2 GB of lidar over 5 to 10 minutes, so keep it in mind if your
internet has a data cap, though only about 30 MB is kept. Elsewhere the download is much smaller.

The map and the ground start downloading as soon as a round on a new course begins, at Windows' lowest priority
for the processor, disk and memory, so the game comes first and less is left to do when you finish. The trees
still wait for the end of the round. To wait for the end for everything: `retrace.py set download_early off`.

The page shows everything inside the course's outer edge, from its OpenStreetMap outline and the course file's
out-of-bounds line, plus about 100 m around the golf: your shots wherever they went, the tees, pins and hazards,
and the mapped fairways, greens, tees and bunkers. Neighbourhoods inside the course stay; ones beyond its edge are
left out.

| | In the United States | Everywhere else |
|---|---|---|
| **Ground** | Public USGS lidar, accurate to centimetres | 5 m worldwide terrain, fitted to your ball heights. It's right where you played, but rougher away from your shots |
| **Trees** | Found in the lidar | Meta and WRI's worldwide 1 m canopy height map, which finds fewer trees |
| **Fairways, greens, bunkers, water** | OpenStreetMap | OpenStreetMap |

Places USGS doesn't cover, even within the US, use the worldwide sources. Surface shapes are only as good as the
course's mapping in OpenStreetMap, so holes nobody has traced keep approximate shapes.

Retrace checks the terrain against where your balls actually landed before using it. If it doesn't fit, or the
course is fictional and has no location, you still get a full replay, with placeholder ground and trees. If a
download fails, for example with no internet, that round's page gets whatever worked, and the next round on the
course tries again. Everything is kept in `C:\Users\<you>\Retrace\course-data`; delete a course's folder there to
download it fresh.

Many course files have no location, only the course's name and town. For those, Retrace looks the course up on
OpenStreetMap by name among the golf courses near that town, and the log says what it found. It finds most real
courses; it can't find one that's mapped under a quite different name, one whose course file names the wrong
town, or one that isn't mapped at all. A course that isn't found is looked for again after a week, or as soon as
an update improves the search. A lidar survey is only used if the balls sit on its ground; otherwise the next
survey, or the worldwide terrain, is tried.

GSPro courses are usually built facing north, but not always. A course that's turned, or on ground too flat to
place it by its heights, is placed by matching its greens to the mapped greens instead.

If a course still has no location, or the wrong one, you can give it one, using the course key `check` shows:

```powershell
.venv\Scripts\python.exe retrace.py set location.Some_Course_GSP "40.1608,-111.5121"
```

Any point on the course will do; the clubhouse is fine.

Credits: map data (c) OpenStreetMap contributors (ODbL); lidar from the USGS 3D Elevation Program; terrain tiles
from Mapzen and the AWS Terrain Tiles dataset; canopy heights from Meta and the World Resources Institute (CC BY 4.0).
The pages credit these too.

## How it works

### Files
- `Install.bat`, `install.ps1`, `Uninstall.bat`: setup and removal
- `retrace.py`: the watcher and the commands above
- `make_viewer.py`: builds one page; `retrace.py` calls it, and you can run it yourself
- `make_index.py`: builds the rounds list from the pages in a folder, and a small `.js` file beside each page with its
  shots, which other rounds' pages load to compare them
- `build_round.py`: parses the round and course data, builds the ground (lidar or placeholder)
- `align_lidar.py`: lines lidar elevation up with GSPro's coordinates (run for you by the build)
- `fetch_osm.py`: downloads a course's OpenStreetMap features (fairways, greens, bunkers, paths...)
- `osm_surfaces.py`: turns those into surfaces in GSPro's coordinates (run for you by the build)
- `lidar_trees.py`: finds the real trees in the lidar point cloud
- `course_data.py`: downloads a course's map, elevation and trees, and solves its alignment
- `viewer.template.html`: the page; the round data is inlined into it

Each page is complete: open it straight from disk or serve it from a bucket. Only comparing rounds needs the `.js` files. The date on the page is the day
GSPro last wrote the round file (the final shot), in the local time of the PC building it.

To run from source instead of using the installer, with Python 3.9 or newer: `python -m venv .venv`, then
`.venv\Scripts\python.exe -m pip install -r requirements.txt`. `requirements.lock` holds the exact versions the installer uses.

To build a page by hand with `make_viewer.py`:

    python make_viewer.py --round path/to/currentRound.dat --course path/to/GSPro/Courses/<Course_GSP> \
        [--lidar lidar/x_lidar.tif --align lidar/x_align.json] \
        [--osm osm/x_golf.json --osm osm/x_cover.json] [--trees lidar/x_trees.json]

### Highlights
The Highlights button at the top (or H) plays the round's best moments in order, picked from the round
when the page loads. Moments are ranked, best first:

1. hole in one
2. albatross
3. eagle (however it was made: holed out, stuck approach and putt, or a long putt)
4. shot holed from off the green
5. birdie (the approach, then the putt rolling in)
6. bomb drive (240+ yd carry) or stuck-it approach (50+ yd to inside 10 ft), ranked together: the longer
   carry or the closer approach first
7. tap-in (any shot from off the green that stops within 24 inches)
8. the round's longest drive
9. long putt holed

The first four are always in the reel; the rest fill it up to ten moments in that order. The longest drive
is the longest that finished in the fairway; if it was a bomb, the bomb's card says so, and a player with any
bombs doesn't get a separate card for it, since a bomb that ran into the rough can be longer. A shot that ends
in a penalty is never a highlight. In rounds with more than
one player, the card leads with the player's name in their colour and the replayed shot is drawn in it. The
best shots play from several angles, cut together under a title card: down the line, a chase cam behind
bomb drives, a slow-motion landing view, and a slow-motion view from the green. Pressing anything else
(or the button again, or Esc) stops it, except Space, which plays it at 2× while held.

The sun/moon button on the hole card switches between light and dark; the choice is remembered in
that browser. Otherwise the page follows the system setting.

### Celebrations in the replay
- A tee shot that carries 240+ yd explodes off the tee and flies as a fireball, unless it ends in a penalty.
- An approach from 50+ yd that finishes inside 10 ft (the target grows to exactly 10 ft), any shot from off the
  green that stops within 24 inches, or any shot holed from off the green.
- Birdie, eagle, albatross and hole in one each fly something out of the cup.
  Press 1-4 on a hole to preview them.

### A course with no course folder
Everything also works from the round file alone, given the course's location (see `location.<key>` above). The course name comes from OpenStreetMap, the pins are worked
out from each shot's distance to the pin, the alignment uses the ball positions alone, and there are no tee-shot
images. USGS stores its surveys in web-map coordinates; the scripts reproject them to UTM metres.

### Real ground from lidar
Free real-world courses are built from public lidar surveys, so the survey lines up with GSPro's
course exactly once its position is found. `align_lidar.py` does that from points where GSPro's
ground height is known (ball rests, roll paths, tees, pins, hazard and boundary outlines): a brute
search over every placement and axis orientation, then a least-squares fit. For Manele, GSPro's x
runs east and z north, there is no rotation or scaling, and GSPro height = lidar elevation + 0.78 m.
Ball rests land within 2 cm of the lidar ground (median), pins within 3 cm. Fictional courses have no
lidar and keep the fitted ground.

### Fairways, greens and bunkers from OpenStreetMap
Golf mappers trace fairways, greens, tees, bunkers, rough, water and cart paths in OpenStreetMap.
`osm_surfaces.py` moves those shapes into GSPro's coordinates through the lidar alignment, then finds
the small shift that puts every pin inside a green and every ball lie on the matching surface (the
imagery mappers trace from is often a few metres off; for Manele it is 8.75 m east, 3.5 m south).
At Manele, with that shift, all 72 pin positions sit inside OSM greens, every green and bunker lie
lands in an OSM green or bunker, and 85% of fairway lies land in an OSM fairway (the rest within a
few metres of the edge). The shapes are drawn into a 1 m-per-pixel surface texture over the
low-poly ground; fairways get mowing stripes along their length. Holes OSM doesn't cover keep the
approximated shapes.

### Real trees from the lidar point cloud
The same survey publishes its raw points as a streamable index, so `lidar_trees.py` reads just the
course area (about 18 million points, roughly 30 seconds). The survey only labels ground, so canopy
height is everything else above the highest ground within a couple of metres (that keeps cliff faces
from passing for trees); OSM building footprints are masked out. Each treetop is a local high point of
the canopy and its crown is the patch of canopy around it, giving every tree a real position, height
and crown radius. Tall, narrow trees are drawn as columns and the rest as spreading crowns at their
measured width, which is a guess at shape, not a species map. Manele comes out at about 10,000 trees,
mostly low kiawe. The point cloud's heights are on a different reference from the elevation model
(23.5 m apart at Manele); the script measures that gap from ground points and removes it.

### What is real and what is placeholder
- Real, from `currentRound.dat`: every shot's flight and roll path, lies, scores, putts,
  penalties, mulligans and launch data, for every player in the round.
- Real, from the course `.GKD` (plain JSON): tee boxes, the pin set played (matched
  automatically), aim points, penalty-area outlines and the out-of-bounds line, card
  yardages, stroke index and rating.
- Real with lidar: the ground, coastline and sea. Without it the terrain is fitted to every
  recorded ball height, since the `.gspcrse` course package is encrypted.
- Real with OpenStreetMap: fairway, green, tee, bunker, water, path and building shapes.
- Real with lidar trees: tree positions, heights and crown sizes (shapes are approximate).
- Placeholder: trees without lidar trees; surface shapes away from recorded lies without OpenStreetMap.
- Club names above the driver are inferred from GSPro's club numbers.
- Guessed: where a missed auto-putt stopped. GSPro records how many putts there were and the first one's length, so the
  misses are drawn stopping a few feet from the hole, and the last one drops on the stroke that finished it.

### Notes on GSPro's round file
- One JSON row per stroke. Coordinates are Unity world metres, the same frame as the `.GKD`.
- `ShotResult`: 0 normal, 1 mulligan (replayed, not counted), 2 penalty (row ends at the drop),
  3 out of bounds / lost ball (the row ends back where the shot was played from, stroke and distance;
  the page shows it as "OB · re-hit").
- `HoleResult`: 7 holed, 3 in play, 2 tee shot finished on a par-3 green.
- Auto-putts have no putt path. Older GSPro versions gave them the last shot's `GlobalShotNumber`; newer ones
  give them their own, copy the previous stroke's shot data, and leave the ball where it was. The row that holes
  out gives the first putt's length in `TotalDistance` (metres).
- Club 26 with no flight points is a real putt (roll path only).
- `DistanceToPin` is metres from where the ball came to rest after the shot, except on the row that holes out,
  where it's the distance the shot started from.
- In the `.GKD`, a tee or pin that isn't used has no position: (0, 0, 0) in older course files, `null` in newer
  ones, even on some enabled tees. Some course files also have no out-of-bounds line or hazards.

## License

Copyright (C) 2026 Joel Weight.

Retrace is free software: you can redistribute it and/or modify it under the terms of the GNU General Public
License, version 3, as published by the Free Software Foundation. It comes with no warranty. See
[LICENSE](LICENSE) for the full terms. In short: you may use, change and share it, even for money, but anything you
share that's built from it must also be under GPL-3.0, with its source code.

This covers Retrace's own code. The data it downloads keeps its own terms: OpenStreetMap data is (c)
OpenStreetMap contributors under the ODbL, and the credits above list the rest.
