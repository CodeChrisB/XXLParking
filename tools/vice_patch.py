"""Patch the installed Bundle Vice scripts in VODKA for the roundabout garage.

Idempotent. Run:  python tools/vice_patch.py

Edits in %LOCALAPPDATA%\\VODKA\\scripts:
  * lib/vice_imo_biens.luau   -> new garage property RondPointParkingGarage, $1000, 38 spaces, Downtown
  * lib/vice_garage_portes.luau -> its garage door spot (east side of the roundabout ring road)
  * vice_garage.luau         -> exports for the Parking Garage mod + no fake papers for our parked cars
  * vice_imo/photos/RondPointParkingGarage.jpg -> listing photo (see tools/make_photo.py)
"""
import os
import sys

V = os.path.join(os.environ["LOCALAPPDATA"], "VODKA", "scripts")
ID = "RondPointParkingGarage"

BIENS_ANCHOR = '    { "g", "Gds41intgrg12gfa", "Garage 2, Peacock Estates", "Peacock Estates", -1229.6, -2601.3, 2.4, 131000, 4, 0, 0 },\n'
BIENS_NEW = '    { "g", "RondPointParkingGarage", "Roundabout Garage, Downtown", "Downtown", -992.9, -2130.5, 2.3, 1000, 38, 0, 0 },\n'

PORTES_ANCHOR = "} :: { [string]: { number } }"
PORTES_NEW = "    RondPointParkingGarage = { -964.9, -2130.52, 2.3, 0.0 },\n} :: { [string]: { number } }"

GARAGE_ANCHOR = 'app = Phone.app({ id = "vice_garage"'
GARAGE_BLOCK = '''
---------------------------------------------------------------- pont avec scripts/parking_garage.luau
-- Le garage du rond-point range ses voitures dans ses places peintes (38 emplacements).
-- Trois fonctions pour le mod Parking Garage :
--   vice.garage_vehicle(h)        : id du véhicule Vice Garage sorti, ou nil
--   vice.garage_store(id, d, g)   : range un véhicule sorti dans une place (état « garage », plus suivi ici)
--   vice.garage_take(id, h, d)    : une voiture quitte sa place : Vice Garage la suit de nouveau (état « sortie »)
vise.exports.provide("vice.garage_vehicle", function(h: any): any
    if type(h) ~= "string" then return nil end
    for id, o in outs do
        if o.h == h and Veh.exists(o.h) then return id end
    end
    return nil
end)
vise.exports.provide("vice.garage_store", function(id: any, data: any, garage: any): (boolean, string?)
    if type(id) ~= "string" then return false, "argument" end
    local v = Vice.vehicle(id)
    if v == nil then return false, "absent" end
    if outs[id] == nil then return false, "absent" end
    local d = v.data or {}
    if type(data) == "table" then
        for k, val in data do d[k] = if val == "" then nil else val end
    end
    local ok, why = Vice.vehicle_set(id, { state = "garage", data = d, garage = if type(garage) == "string" then garage else nil })
    if not ok then return false, why end
    outs[id] = nil
    blip(id)
    return true
end)
vise.exports.provide("vice.garage_take", function(id: any, h: any, data: any): (boolean, string?)
    if type(id) ~= "string" or type(h) ~= "string" or not Veh.exists(h) then return false, "argument" end
    local v = Vice.vehicle(id)
    if v == nil then return false, "absent" end
    if outs[id] ~= nil and outs[id].h ~= h then return false, "deja" end
    local d = v.data or {}
    if type(data) == "table" then
        for k, val in data do d[k] = if val == "" then nil else val end
    end
    local ok, why = Vice.vehicle_set(id, { state = "sortie", data = d })
    if not ok then return false, why end
    local x, y, z = Veh.position(h)
    outs[id] = { h = h, x = x or 0, y = y or 0, z = z or 0, a = Veh.heading(h), km = d.km or 0, moved = 0, mo = d.mo or 100 }
    return true
end)

'''

STOLEN_ANCHOR = '''local function stolen(): any
    local h = Veh.mine()
    if h == nil then
        return nil
    end
'''
STOLEN_NEW = '''local function stolen(): any
    local h = Veh.mine()
    if h == nil then
        return nil
    end
    -- voiture garée dans une place peinte du Parking Garage : pas un véhicule volé
    local okp, isp = pcall(vise.exports.call, "parking_garage.mine", h)
    if okp and isp == true then
        return nil
    end
'''


def patch(path, anchor, new, marker):
    with open(path, "r", encoding="utf-8") as f:
        t = f.read()
    if marker in t:
        print("already patched:", os.path.basename(path))
        return False
    if anchor not in t:
        print("ANCHOR NOT FOUND:", path)
        sys.exit(1)
    t = t.replace(anchor, new, 1)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(t)
    print("patched:", os.path.basename(path))
    return True


def main():
    patch(os.path.join(V, "lib", "vice_imo_biens.luau"), BIENS_ANCHOR, BIENS_ANCHOR + BIENS_NEW, ID)
    patch(os.path.join(V, "lib", "vice_garage_portes.luau"), PORTES_ANCHOR, PORTES_NEW, ID)
    patch(os.path.join(V, "vice_garage.luau"), GARAGE_ANCHOR, GARAGE_BLOCK + GARAGE_ANCHOR, "vice.garage_store")
    patch(os.path.join(V, "vice_garage.luau"), STOLEN_ANCHOR, STOLEN_NEW, "parking_garage.mine")
    photo = os.path.join(V, "vice_imo", "photos", ID + ".jpg")
    print("photo:", photo, "ok" if os.path.exists(photo) else "MISSING (run tools/make_photo.py --write)")


if __name__ == "__main__":
    main()
