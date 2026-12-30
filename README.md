**Parking Garage** turns the City Hall roundabout lot into your own 38-spot garage that you buy in the **Vice Imo** real-estate app for **$1,000**. It works with Bundle Vice: owned cars live in the Vice Garage app just like at any other garage.

## What it does

- **Buy the garage** in the phone app **Vice Imo** > Garages > "Roundabout Garage, Downtown" ($1,000, 38 spaces). Before you buy it, the lot does nothing.
- **Park any car** in one of the 38 painted spots: drive into a free spot, open the VISE Menu > Parking Garage > **Park my car**. The car (model and paint) is saved to that spot.
- When you come back near the lot (or load a save), the parked cars are placed again in their spots. Drive a stored car away (more than 12 m) and its spot is free again.
- **Vice Garage app** (same as any other garage you own):
  - Cars bought in Vice Auto with this garage, cars from fake papers and cars stored at the door ("Ranger ici" / D-pad right near the door) are parked in a free painted spot on their own.
  - "Sortir devant le garage" takes a car out: it appears on the roundabout ring road at the door point (east side, -964.9, -2130.5), its spot is freed.
  - Delivery, repair, insurance, fake papers and selling in Vice Auto all work as usual.
  - The 38 spaces are shared: a car in a spot takes one of the 38 places in Vice Garage.
- **No NPC car** may stand or park in a spot: a stopped non-garage car within 3.2 m of a spot centre is removed from the lot (delete; if the game keeps it, it is moved to open water far away).
- One VISE Menu page does the rest: status (also shows if the garage is yours yet), mark a spot, row builder, undo, clear, on/off.

## Keys and menu

| Action | Key |
|---|---|
| Mark a spot at your car | F7 |
| Row: first stall, then last stall | F8 |
| Park the car you sit in | VISE Menu (Insert / F4) > Parking Garage > Park my car |
| Status, undo, clear, on/off | VISE Menu (Insert / F4) > Parking Garage |

## You need

- Game build 1.0.2.1, VISE (tested with 1.1.0)
- **Bundle Vice** installed in the same `scripts` folder (Vice Core, Vice Imo, Vice Garage, Vice Auto + their libs and pictures). Without Bundle Vice the lot still works as a plain 38-spot parking garage.

## Install

1. Copy `scripts/parking_garage.luau` into the VISE `scripts` folder (VODKA: `%LOCALAPPDATA%\VODKA\scripts`).
2. Install Bundle Vice (scripts + libs + data files from `Bundle Vice\fichiers\scripts`, then the English files from `langues\en\scripts` over them; plugins `bhm-alarm-guard.asi`, `drug-inv.asi` into `plugins`). Already done on this PC 2026-12-29.
3. Patch Bundle Vice for the roundabout property (idempotent):
   - `python tools/vice_patch.py` adds the property to `lib\vice_imo_biens.luau`, its door spot to `lib\vice_garage_portes.luau`, and three exports + one check to `vice_garage.luau`.
   - `python tools/make_photo.py --write` writes the listing photo `vice_imo\photos\RondPointParkingGarage.jpg` (480x270, from the noon overhead shot).

## The property (data)

- `sort g`, id `RondPointParkingGarage`, name "Roundabout Garage, Downtown", zone "Downtown", x/y/z -992.9 / -2130.5 / 2.3, price **1000** (raise the number in `lib\vice_imo_biens.luau` to change it), places **38**.
- Door (for "Sortir devant le garage" / "Ranger ici"): `RondPointParkingGarage = { -964.9, -2130.52, 2.3, 0.0 }` (east side of the ring road, about 28 m from the island centre).
- Bridge between the two mods (in `vice_garage.luau`):
  - `vice.garage_vehicle(handle)` -> Vice vehicle id of a vehicle out on the road, or nil
  - `vice.garage_store(id, data, garage)` -> store a car that is out into our spot (state "garage", no longer followed by Vice Garage)
  - `vice.garage_take(id, handle, data)` -> the car left its spot: Vice Garage follows it again (state "sortie")
  - Vice Garage asks `parking_garage.mine(handle)` before offering fake papers for a car in one of our spots.

## Good to know

- Saved per spot: car model, the 4 paint items and (for Vice cars) the Vice vehicle id. Other tuning parts (wheels, body kits) are not saved.
- Stored cars are placed only while you are near the lot (170 m). They are no longer deleted when you drive away; they just stay.
- `DELETE_ENTITY` does not take on vehicles in this build (probed live: mission entity set, call ok, car still there). The mod still calls it, then moves a car the game keeps to open water at (-700, -2000) — measured water, no ground.
- The spots and cars are kept in `scripts\.data\parking_garage.json` (not in the save game).
- Single player only. Unofficial fan project, not connected to Rockstar.

## The roundabout lot

- City Hall roundabout (centre about -992.91, -2130.52): 26 inner-ring bays around the island (bays 3 and 4 are hatched in the game and have no spot) + 12 outer bays (7 in the bottom-left arc, 5 in the east row) = **38 spots**. Cars are placed nose to the island on the inner ring, nose out on the outer bays.
- The spots were worked out from a picture straight down (`tools\lot_spots.py`); run it with `--write` to put this lot back after you marked other spots.
- Other lot: VISE Menu > Parking Garage > Clear all spots, then mark spots with F7 / F8.

## Tools

| Tool | What |
|---|---|
| `tools\lot_spots.py` | builds the 38 roundabout spots + overlay picture; `--write` writes the storage |
| `tools\make_photo.py` | listing photo 480x270 (`--write` to save it) |
| `tools\vice_patch.py` | patches the installed Bundle Vice files (idempotent) |
| `tools\disasm_native.py` | disassemble a native handler by RVA (x64) |
| `tools\mm3.py` | mm3_64 model hash |
| others (`layout*.py`, `scan_rings.py`, `outer_*.py`, `viewshot.py` ...) | measuring scripts from the spot hunt |

Tests: `sh test.sh` (7 tests + VISE validator). Deploy: `sh deploy.sh` (copies the script into VODKA; hot-reload needs a content change: `printf '\n' >>` the deployed file).
