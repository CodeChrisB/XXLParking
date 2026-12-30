--!strict
-- Parking Garage: turn a parking lot into your own garage of up to 40 car spots.
--
-- How to use:
--   * Buy the garage in the Vice Imo phone app ($1,000, "Roundabout Garage, Downtown").
--     The spots only work once the property is yours.
--   * VISE Menu (Insert / F4) > Parking Garage: Park my car, Status, Undo, Clear, on/off.
--   * F7: mark a spot at the car (or at you).
--   * F8: in the first stall of a row, then in the last stall -> the row is split into spots.
--   * Drive a car into a free spot, open the menu and press "Park my car".
--   * Stored cars come back when you return to the lot (model and paint are saved).
--     Drive a stored car away and its spot is free again.
--   * Cars owned through Vice (Vice Auto, fake papers...) kept in this garage are the same
--     cars: Vice Garage (phone app) lists them at this garage, takes them out / delivers /
--     repairs them, and they park in the painted spots. A car stored in Vice Garage at this
--     property gets a free spot on its own. Without Bundle Vice the lot always works.
--
-- Spawning follows the VISE method (see Bundle Vice, MIT: vice_vehicules.luau):
-- request the model, VISE::_CREATE_VEHICLE, find the vehicle near the spot, keep it as a
-- mission entity. Paint = the 4 paint mod items read and written on the vehicle.

local MenuBridge = require("menu_bridge")

local MAX_SPOTS = 64 -- also the estate plugin's limit and the number of sign props (pg_sign_01..64)
local SPOT_PITCH = 2.6 -- stall width in metres, used to count the spots of a marked row
local SPAWN_DIST = 300.0 -- place stored cars when the player is this close to the lot (m); they then stay
local GEN_EVERY = 5.0 -- seconds between "no parked-car generators in the lot" calls
local PARK_DIST = 6.0 -- a car counts as inside a spot up to this far from the spot centre (m)
local TAKEN_DIST = 12.0 -- a stored car moved this far from its spot has left the lot (m)
local NEAR_DIST = 3.2 -- a car this close to a spot centre occupies the spot (m)
local PAINT_SLOTS = { 0xFDB508CB, 0x96853611, 0x32A87BF6, 0x5A3D8325 }
local KEY_MARK = "F7"
local KEY_ROW = "F8"
local ZERO = "0x0000000000000000"
local PROPERTY_ID = "RondPointParkingGarage" -- the garage property in Vice Imo (lib/vice_imo_biens.luau)
local GARAGE_PRICE = 1000 -- its price, shown when it is not bought yet

local N = vise.native
local spots: { any } = {} -- spots[i] = { x, y, z, heading }
local cars: { any } = {} -- cars[i] = { m = model hash, p = paint text, v = Vice vehicle id or nil } or false
local live: { [number]: string } = {} -- spot index -> vehicle handle placed in it
local row_start: any = nil -- first stall of a row being marked { x, y, z, heading }
local spawns: { [number]: any } = {} -- spot index -> vehicle being placed { i, m, p, step, t, asked, z }
local MAX_JOBS = 12 -- cars placed at the same time
local pending: string? = nil
local enabled = true
local tick_acc = 0.0
local FRIEND_TTL = 2250 -- maintain rounds (~15 min) a car that was yours is safe from the NPC clean-up
local friendly: { [string]: number } = {} -- vehicle handle -> rounds left
local clean_try: { [string]: number } = {} -- vehicle handle -> rounds before the same car is touched again
local gen_t = GEN_EVERY -- seconds since the generators were last switched off
local gen_off = false -- true while we hold the lot's vehicle generators off
local last_car: string? = nil -- the car the player sat in during the last tick (auto-park on exit)

local function log(s: string) vise.log("parking_garage: " .. s) end

local function notify(text: string)
    pcall(vise.gameui.notice, "tip", "Parking Garage", text, nil, 4)
end

local function call(name: string, sig: string, ...: any): (boolean, ...any)
    if not N.available() then return false end
    return pcall(N.call, name, sig, ...)
end

local function dist2(ax: number, ay: number, bx: number, by: number): number
    local dx, dy = ax - bx, ay - by
    return dx * dx + dy * dy
end

local save: () -> ()

-- ---------------------------------------------------------------- Bundle Vice bridge

local function vice_installed(): boolean
    local ok, has = pcall(function()
        return type(vise.exports) == "table" and vise.exports.has("vice.status") == true
    end)
    return ok and has == true
end

local function vice_call(name: string, ...: any): (boolean, ...any)
    return pcall(vise.exports.call, "vice." .. name, ...)
end

-- true: the garage is ours (or Bundle Vice is not installed at all: the lot always works).
-- false: Bundle Vice is there but the property is not bought yet. nil: Vice core not answered yet.
local function owned(): boolean?
    if not vice_installed() or vise.storage.get("bought") == true then return true end
    local ok, p = vice_call("property", PROPERTY_ID)
    if not ok then return nil end
    return p ~= nil
end

local function vice_vehicle(id: any): any
    if type(id) ~= "string" or not vice_installed() then return nil end
    local ok, v = vice_call("vehicle", id)
    return if ok and type(v) == "table" then v else nil
end

-- The Vice Garage id of a live vehicle on the road (spawned by Vice Garage), or nil.
local function vice_id_of(h: string): string?
    if not vice_installed() then return nil end
    local ok, id = vice_call("garage_vehicle", h)
    return if ok and type(id) == "string" then id else nil
end

-- Hand the parked car over to Vice Garage as stored in this garage (state "garage").
local function vice_store(vid: string, spot: number, paint: string): boolean
    local ok, done = vice_call("garage_store", vid, { spot = spot, p = paint }, PROPERTY_ID)
    return ok and done == true
end

-- The car leaves its spot for good: Vice Garage follows it again on the road (state "sortie").
local function vice_take(vid: string, h: string): boolean
    local ok, done = vice_call("garage_take", vid, h, { spot = "" })
    return ok and done == true
end

local function vice_vehicles(): { any }
    local out: { any } = {}
    if not vice_installed() then return out end
    local from = 1
    for _ = 1, 50 do
        local ok, page = vice_call("page", "vehicules", from)
        if not ok or type(page) ~= "table" or #page == 0 then break end
        for _, v in page do out[#out + 1] = v end
        from += #page
    end
    return out
end

-- A car stored in Vice Garage at this property but not in a spot yet gets a free spot.
local function vice_pickup()
    if not vice_installed() then return end
    for _, v in vice_vehicles() do
        if v.state == "garage" and v.garage == PROPERTY_ID and type(v.id) == "string" and type(v.model) == "string" then
            local used = false
            for i = 1, #spots do
                local q = cars[i]
                if type(q) == "table" and q.v == v.id then
                    used = true
                    break
                end
            end
            if not used then
                local want = if type(v.data) == "table" then v.data.spot else nil
                local pick: number? = nil
                if type(want) == "number" and want >= 1 and want <= #spots and want == math.floor(want)
                    and (cars[want] == false or cars[want] == nil) then
                    pick = want
                else
                    for i = 1, #spots do
                        if cars[i] == false or cars[i] == nil then
                            pick = i
                            break
                        end
                    end
                end
                if pick ~= nil then
                    local m = tostring(vise.mm3_64(v.model))
                    local paint = if type(v.data) == "table" and type(v.data.p) == "string" then v.data.p else ""
                    cars[pick] = { m = m, p = paint, v = v.id }
                    save()
                    log(string.format("spot %d: Vice Garage car %s (%s) gets the spot", pick, tostring(v.name), v.model))
                end
            end
        end
    end
end

-- ---------------------------------------------------------------- storage

local function load()
    spots = {}
    cars = {}
    live = {}
    local s = vise.storage.get("spots")
    if type(s) == "table" then
        for i = 1, math.min(#s, MAX_SPOTS) do
            local q = s[i]
            if type(q) == "table" and type(q[1]) == "number" and type(q[2]) == "number" then
                spots[#spots + 1] = {
                    q[1],
                    q[2],
                    if type(q[3]) == "number" then q[3] else 0.0,
                    if type(q[4]) == "number" then q[4] else 0.0,
                }
                cars[#cars + 1] = false
            end
        end
    end
    local c = vise.storage.get("cars")
    if type(c) == "table" then
        for i = 1, #spots do
            local q = c[i]
            if type(q) == "table" and type(q.m) == "string" and q.m ~= "" then
                cars[i] = {
                    m = q.m,
                    p = if type(q.p) == "string" then q.p else "",
                    v = if type(q.v) == "string" and q.v ~= "" then q.v else nil,
                }
            end
        end
    end
    enabled = vise.storage.get("enabled") ~= false
end

function save()
    local s, c = {}, {}
    for i = 1, #spots do
        local p = spots[i]
        s[i] = { p[1], p[2], p[3], p[4] }
        local q = cars[i]
        c[i] = if type(q) == "table" then { m = q.m, p = q.p, v = q.v } else false
    end
    vise.storage.set("spots", s)
    vise.storage.set("cars", c)
end

-- ---------------------------------------------------------------- world helpers

local function ground(x: number, y: number, top: number): number?
    local z_buf, n_buf = buffer.create(8), buffer.create(32)
    local ok, hit = call("MISC::GET_GROUND_Z_AND_NORMAL_FOR_3D_COORD", "v3,buf,buf->b", x, y, top, z_buf, n_buf)
    if ok and hit == true then
        local g = buffer.readf32(z_buf, 0)
        if g == g and math.abs(g - top) < 40.0 then return g end
    end
    return nil
end

local function player(): string?
    local ok, ped = call("PLAYER::PLAYER_PED_ID", "->h")
    if ok and N.handle_valid(ped) then return ped end
    return nil
end

local function exists(h: any): boolean
    if type(h) ~= "string" or not N.handle_valid(h) then return false end
    local ok, e = call("ENTITY::DOES_ENTITY_EXIST", "h->b", h)
    return ok and e == true
end

local function coords(h: string): (number?, number?, number?)
    local ok, x, y, z = call("ENTITY::GET_ENTITY_COORDS", "h,b->v3", h, false)
    if ok and type(x) == "number" and type(y) == "number" then return x, y, z end
    return nil, nil, nil
end

local function heading_of(h: string): number
    local ok, a = call("ENTITY::GET_ENTITY_HEADING", "h->f32", h)
    return if ok and type(a) == "number" and a == a then a else 0.0
end

local function my_vehicle(): string?
    local ped = player()
    if ped == nil then return nil end
    local ok, veh = call("PED::GET_VEHICLE_PED_IS_USING", "h,b->h", ped, false)
    if ok and exists(veh) then return veh end
    return nil
end

local function speed_of(h: string): number
    local ok, s = call("ENTITY::GET_ENTITY_SPEED", "h->f32", h)
    return if ok and type(s) == "number" then s else 0.0
end

local function norm_model(m: any): string
    local s = string.lower(tostring(m))
    s = string.gsub(s, "^0x", "")
    s = string.gsub(s, "^0+", "")
    return s
end

local function model_of(h: string): string?
    local ok, m = call("ENTITY::GET_ENTITY_MODEL", "h->u64", h)
    if ok and m ~= nil then return tostring(m) end
    return nil
end

-- Closest vehicle to a point. model = nil: any vehicle.
local function closest_vehicle(x: number, y: number, z: number, r: number, model: string?): string?
    for _, flags in { 0, 70, 127 } do
        local ok, h = call("VEHICLE::GET_CLOSEST_VEHICLE", "v3,f32,u64,i32->h", x, y, z, r, model or ZERO, flags)
        if ok and exists(h) then return h end
    end
    return nil
end

-- All vehicles within r of a point. GET_CLOSEST_VEHICLE misses ambient parked cars (seen in game
-- 2026-12-30), so the NPC check lists them like chaos_mode does (itemset + indexed items).
local function vehicles_near(x: number, y: number, z: number, r: number): { string }
    local out: { string } = {}
    local ok, set = call("ITEMSETS::CREATE_ITEMSET", "b->i32", true)
    if not ok or type(set) ~= "number" or set == 0 then return out end
    call("ENTITY::_GET_ENTITIES_NEAR_POINT", "v3,f32,i32,i32->i32", x, y, z, r, set, 2)
    local _, n = call("ITEMSETS::GET_ITEMSET_SIZE", "i32->i32", set)
    for i = 0, math.min(type(n) == "number" and n or 0, 200) - 1 do
        local _, item = call("ITEMSETS::GET_INDEXED_ITEM_IN_ITEMSET", "i32,i32->i32", i, set)
        if type(item) == "number" and item ~= 0 then
            local _, h = call("MISC::_GET_VEHICLE_FROM_INDEXED_ITEM", "i32->h", item)
            if exists(h) then out[#out + 1] = h end
        end
    end
    call("ITEMSETS::DESTROY_ITEMSET", "i32->", set)
    return out
end

local function delete_vehicle(h: string)
    call("ENTITY::SET_ENTITY_AS_MISSION_ENTITY", "h,b,b->", h, true, true)
    local b = buffer.create(16)
    buffer.writestring(b, 0, h, 16)
    call("ENTITY::DELETE_ENTITY", "buf->", b)
end

-- Far water spot where a car the game keeps is sent (measured with tools/probe_water.luau).
local JUNK_X, JUNK_Y, JUNK_Z = -700.0, -2000.0, 3.0

-- Gets a car out of the lot. DELETE_ENTITY does not always take on a vehicle in this build, so a
-- car that is still there is moved to the far water spot instead.
local function discard(h: string)
    if not exists(h) then return end
    delete_vehicle(h)
    if exists(h) then
        call("ENTITY::SET_ENTITY_COORDS_NO_OFFSET", "h,v3,b,b,b,f32->", h, JUNK_X, JUNK_Y, JUNK_Z, false, false, false, 0.0)
    end
end

-- Removes another car from spot i (NPC car or a parked car in the way). If the car does not go away,
-- it is left alone for a while, so the mod does not fight the game every round.
-- Never move a car with the player on it (a car going to the water spot took the player along from
-- its truck bed, seen in game 2026-12-30). PED::IS_PED_ON_SPECIFIC_VEHICLE reads ped + vehicle handle,
-- returns a bool (disassembly at RVA 0x4BF5BF0).
local function player_on(v: string): boolean
    local ped = player()
    if ped == nil then return false end
    local ok, on = call("PED::IS_PED_ON_SPECIFIC_VEHICLE", "h,h->b", ped, v)
    return ok and on == true
end

local function remove_other(i: number, occ: string, what: string)
    clean_try[occ] = 25
    if player_on(occ) then return end
    discard(occ)
    local p = spots[i]
    local nx, ny = coords(occ)
    if exists(occ) and nx ~= nil and dist2(nx, ny, p[1], p[2]) <= NEAR_DIST * NEAR_DIST then
        clean_try[occ] = 500 -- the game keeps this car here: try again in ~3 min, not every round
        log(string.format("spot %d: car stays (%s)", i, what))
    else
        log(string.format("spot %d: removed %s", i, what))
    end
end

local function read_paint(h: string): string
    local t = {}
    for i = 1, 4 do
        local ok, c = call("VEHICLE::_GET_CURRENT_MOD_ITEM_IN_SLOT_ON_VEHICLE", "h,u32->u32", h, PAINT_SLOTS[i])
        t[i] = if ok and type(c) == "number" and c > 0 and c < 0xFFFFFFFF then string.format("%x", c) else "0"
    end
    return table.concat(t, ".")
end

local function apply_paint(h: string, text: string)
    if type(text) ~= "string" then return end
    for code in string.gmatch(text, "%x+") do
        local c = tonumber(code, 16)
        if c ~= nil and c > 0 then
            call("VEHICLE::_ADD_MOD_ITEM_TO_VEHICLE", "h,u32,b->b", h, c, false)
        end
    end
end

local function lot_center(): (number?, number?)
    local n, sx, sy = 0, 0.0, 0.0
    for i = 1, #spots do
        local p = spots[i]
        sx += p[1]
        sy += p[2]
        n += 1
    end
    if n == 0 then return nil, nil end
    return sx / n, sy / n
end

-- The game's parked-car generators (the NPC cars that spawn standing in bays) off inside the lot.
-- VEHICLE::SET_ALL_VEHICLE_GENERATORS_ACTIVE_IN_AREA reads min v3, max v3, one bool (disassembly of
-- its handler at RVA 0x4A8DE20, 2026-12-29). Repeated every few seconds: a save load resets it.
local function generators(active: boolean)
    if #spots == 0 then return end
    local x0, y0, z0, x1, y1, z1 = math.huge, math.huge, math.huge, -math.huge, -math.huge, -math.huge
    for i = 1, #spots do
        local p = spots[i]
        x0, y0, z0 = math.min(x0, p[1]), math.min(y0, p[2]), math.min(z0, p[3])
        x1, y1, z1 = math.max(x1, p[1]), math.max(y1, p[2]), math.max(z1, p[3])
    end
    call("VEHICLE::SET_ALL_VEHICLE_GENERATORS_ACTIVE_IN_AREA", "v3,v3,b->",
        x0 - 5.0, y0 - 5.0, z0 - 5.0, x1 + 5.0, y1 + 5.0, z1 + 10.0, active)
    gen_off = not active
end

-- ---------------------------------------------------------------- spots

local function is_live(h: string): boolean
    for j = 1, #spots do
        if live[j] == h then return true end
    end
    return false
end

local function free_count(): number
    local n = 0
    for i = 1, #spots do
        if cars[i] == false or cars[i] == nil then n += 1 end
    end
    return n
end

local function parked_count(): number
    local n = 0
    for i = 1, #spots do
        if type(cars[i]) == "table" then n += 1 end
    end
    return n
end

local function mark_here()
    local ped = player()
    if ped == nil then return end
    local e = my_vehicle() or ped
    local x, y, z = coords(e)
    if x == nil then return end
    if #spots >= MAX_SPOTS then
        notify("No free spot left (40 max)")
        return
    end
    for i = 1, #spots do
        local p = spots[i]
        if dist2(p[1], p[2], x, y) < 1.2 * 1.2 then
            notify("There is already a spot here")
            return
        end
    end
    spots[#spots + 1] = { x, y, z or 0.0, heading_of(e) }
    cars[#cars + 1] = false
    save()
    notify(string.format("Spot %d marked (%d / %d)", #spots, #spots, MAX_SPOTS))
    log(string.format("marked spot %d at %.2f %.2f %.2f", #spots, x, y, z or 0.0))
end

local function row_mark()
    local ped = player()
    if ped == nil then return end
    local e = my_vehicle() or ped
    local x, y, z = coords(e)
    if x == nil then return end
    if row_start == nil then
        row_start = { x, y, z or 0.0, heading_of(e) }
        notify("Row start saved. Go to the last stall of the row and press F8 again.")
        log(string.format("row start at %.2f %.2f", x, y))
        return
    end
    local d = math.sqrt(dist2(row_start[1], row_start[2], x, y))
    local count = math.floor(d / SPOT_PITCH + 0.5) + 1
    local room = MAX_SPOTS - #spots
    if count < 2 then
        notify("Too close to the row start. Park in the last stall of the row first.")
        return
    end
    if count > room then
        notify(string.format("That row needs %d spots, only %d are free", count, room))
        return
    end
    local h = row_start[4]
    for k = 0, count - 1 do
        local t = k / (count - 1)
        spots[#spots + 1] = {
            row_start[1] + (x - row_start[1]) * t,
            row_start[2] + (y - row_start[2]) * t,
            row_start[3] + ((z or row_start[3]) - row_start[3]) * t,
            h,
        }
        cars[#cars + 1] = false
    end
    row_start = nil
    save()
    notify(string.format("Row added: %d spots (%d / %d)", count, #spots, MAX_SPOTS))
    log(string.format("row of %d spots added, %.1f m long", count, d))
end

local function undo_spot()
    local i = #spots
    if i == 0 then
        notify("No spots to undo")
        return
    end
    local h = live[i]
    if h ~= nil then
        if exists(h) and h ~= my_vehicle() then discard(h) end
        live[i] = nil
    end
    spots[i] = nil
    cars[i] = nil
    row_start = nil
    save()
    notify(string.format("Spot %d removed (%d left)", i, #spots))
    log("undo spot " .. tostring(i))
end

local function clear_spots()
    local mine = my_vehicle()
    for i = 1, #spots do
        local h = live[i]
        if h ~= nil then
            if exists(h) and h ~= mine then discard(h) end
            live[i] = nil
        end
    end
    spots, cars, row_start, spawns = {}, {}, nil, {}
    save()
    notify("All spots and stored cars cleared")
    log("cleared all spots")
end

-- ---------------------------------------------------------------- park

-- auto = the player just got out of `car`: park it only if it stands inside a free spot, say nothing otherwise.
local function do_park(car: string?, auto: boolean?)
    local own = owned()
    if own ~= true then
        if not auto then
            notify(string.format("This garage is not yours yet: buy it in Vice Imo (phone) for $%d", GARAGE_PRICE))
        end
        return
    end
    local veh = car or my_vehicle()
    if veh == nil then
        notify("Get in a car first")
        return
    end
    if auto and (is_live(veh) or not exists(veh) or speed_of(veh) > 1.0) then return end
    local x, y = coords(veh)
    if x == nil then return end
    local r = if auto then NEAR_DIST else PARK_DIST
    local best, best_d = nil, r * r
    for i = 1, #spots do
        local q = cars[i]
        if q == false or q == nil then
            local p = spots[i]
            local d = dist2(p[1], p[2], x, y)
            if d <= best_d then best, best_d = i, d end
        end
    end
    if best == nil then
        if not auto then notify("No free spot within 6 m. Park inside a free spot first.") end
        return
    end
    for i = 1, #spots do
        if live[i] == veh and i ~= best then
            live[i] = nil
            cars[i] = false
        end
    end
    local m = model_of(veh)
    if m == nil then
        notify("Could not read the car model")
        return
    end
    local paint = read_paint(veh)
    local vid = vice_id_of(veh)
    cars[best] = { m = m, p = paint, v = vid }
    live[best] = veh
    call("ENTITY::SET_ENTITY_AS_MISSION_ENTITY", "h,b,b->", veh, true, true)
    call("VEHICLE::SET_VEHICLE_HAS_BEEN_OWNED_BY_PLAYER", "h,b->", veh, true)
    if vid ~= nil and not vice_store(vid, best, paint) then
        cars[best].v = nil
        log(string.format("spot %d: Vice Garage did not keep the car (%s)", best, vid))
    end
    save()
    notify(string.format("Parked in spot %d (%d / %d spots used)", best, #spots, MAX_SPOTS))
    log(string.format("parked %s in spot %d paint %s%s", tostring(m), best, paint, if vid ~= nil then " vice " .. vid else ""))
end

-- Fills up to `count` free spots with random cars (Vice Auto catalogue: sedans to pickups) and
-- marks the garage as bought (it was bought in the game's own Vice City Real Estate app).
-- tools/fill_super.py fills every spot with super cars (paint + wrap codes from the game files); 53 spots since 2026-12-30, numbered apron 1-4 (1 = left seen from the lot), outer 5-27, centre ring 28-53
local function fill_random(count: number)
    vise.storage.set("bought", true)
    local ok, cat = pcall(require, "vice_auto_catalogue")
    local models: { string } = {}
    if ok and type(cat) == "table" and type(cat.vehicules) == "table" then
        for _, v in cat.vehicules do
            if type(v[1]) == "number" and v[1] <= 7 and type(v[2]) == "string" then models[#models + 1] = v[2] end
        end
    end
    if #models == 0 then models = { "primo", "stanier", "buffalo", "emperor", "greta", "willard" } end
    local n = 0
    for i = 1, #spots do
        if n >= count then break end
        if cars[i] == false or cars[i] == nil then
            local name = models[math.random(#models)]
            cars[i] = { m = tostring(vise.mm3_64(name)), p = "" }
            n += 1
            log(string.format("spot %d: random car %s", i, name))
        end
    end
    save()
    notify(string.format("%d random cars parked in your garage", n))
end

-- ---------------------------------------------------------------- spawn

local function spawn_done(s: any)
    call("STREAMING::SET_MODEL_AS_NO_LONGER_NEEDED", "u64->", s.m)
    spawns[s.i] = nil
end

local function jobs(): number
    local n = 0
    for _ in spawns do n += 1 end
    return n
end

local function step_one(s: any, dt: number)
    local p = spots[s.i]
    if p == nil then spawn_done(s); return end
    s.t += dt
    if s.step == "model" then
        if not s.asked then
            s.asked = true
            local ok, valid = call("STREAMING::IS_MODEL_VALID", "u64->b", s.m)
            if ok and valid == false then
                log("model not valid " .. tostring(s.m))
                spawn_done(s)
                return
            end
            call("STREAMING::REQUEST_MODEL", "u64->", s.m)
        end
        local ok, loaded = call("STREAMING::HAS_MODEL_LOADED", "u64->b", s.m)
        if ok and loaded == true then
            local g = ground(p[1], p[2], p[3] + 2.0)
            s.z = g or p[3]
            local _, took = call("VISE::_CREATE_VEHICLE", "u64,v3,f32->i32", s.m, p[1], p[2], s.z + 0.5, p[4])
            if took == 1 then
                s.step, s.t = "find", 0.0
            elseif type(took) == "number" and took ~= 0 then
                log("create refused " .. tostring(took))
                spawn_done(s)
            end
        elseif s.t > 15.0 then
            log("model load timeout")
            spawn_done(s)
        end
        return
    end
    -- small radius and never a car already placed: same-model neighbours (2.7 m apart) took one car twice
    local h = closest_vehicle(p[1], p[2], s.z, 1.5, s.m)
    if h ~= nil and is_live(h) then h = nil end
    if h ~= nil then
        call("ENTITY::SET_ENTITY_AS_MISSION_ENTITY", "h,b,b->", h, true, true)
        call("VEHICLE::SET_VEHICLE_HAS_BEEN_OWNED_BY_PLAYER", "h,b->", h, true)
        call("VEHICLE::SET_VEHICLE_ON_GROUND_PROPERLY", "h,b,i32,b->b", h, true, 0, true)
        apply_paint(h, s.p)
        live[s.i] = h
        log(string.format("spot %d: %s placed", s.i, tostring(s.m)))
        spawn_done(s)
    elseif s.t > 8.0 then
        log(string.format("spot %d: spawn not found", s.i))
        spawn_done(s)
    end
end

local function step_spawn(dt: number)
    for _, s in spawns do step_one(s, dt) end
end

-- Checks the placed cars and places stored cars when the player comes near the lot.
local function maintain()
    local ped = player()
    if ped == nil then return end
    local px, py = coords(ped)
    if px == nil then return end
    local own = owned()
    if own == nil then return end -- Vice core not ready yet
    local cx, cy = lot_center()
    if cx == nil then return end
    local dc = math.sqrt(dist2(px, py, cx, cy))
    local mine = my_vehicle()
    for h, n in pairs(friendly) do
        if n <= 1 or not exists(h) then friendly[h] = nil else friendly[h] = n - 1 end
    end
    for h, n in pairs(clean_try) do
        if n <= 1 or not exists(h) then clean_try[h] = nil else clean_try[h] = n - 1 end
    end
    if mine ~= nil then friendly[mine] = FRIEND_TTL end

    -- Vice Garage sync: a car taken out / delivered / wrecked in the phone app frees its spot.
    for i = 1, if own then #spots else 0 do
        local q = cars[i]
        if type(q) == "table" and q.v ~= nil then
            local v = vice_vehicle(q.v)
            if v == nil then
                -- sold in Vice Auto or gone: the car leaves its spot too
                local h = live[i]
                if h ~= nil and exists(h) and h ~= mine then discard(h) end
                live[i] = nil
                cars[i] = false
                save()
                log(string.format("spot %d: the Vice Garage car is gone, spot free", i))
            elseif v.state ~= "garage" or (v.garage ~= nil and v.garage ~= PROPERTY_ID) then
                local h = live[i]
                if h ~= nil and exists(h) and h ~= mine then discard(h) end
                live[i] = nil
                cars[i] = false
                save()
                log(string.format("spot %d: Vice Garage took the car back (%s)", i, tostring(v.state)))
            end
        end
    end
    if own then vice_pickup() end

    -- every round goes through all spots: stored cars are placed (several at once), NPC cars removed
    local spawning = dc <= SPAWN_DIST
    for i = 1, #spots do
        local p = spots[i]
        local h = live[i]
        local q = cars[i]
        if h ~= nil then
            if not exists(h) then
                live[i], h = nil, nil
            else
                local x, y = coords(h)
                if x ~= nil and dist2(x, y, p[1], p[2]) > TAKEN_DIST * TAKEN_DIST then
                    local vid = if type(q) == "table" then q.v else nil
                    if vid ~= nil then vice_take(vid, h) end
                    live[i], h = nil, nil
                    cars[i] = false
                    save()
                    notify(string.format("Spot %d is free again", i))
                    log(string.format("spot %d left, now free", i))
                end
            end
        end
        if h == nil and spawning and spawns[i] == nil then
            local occ = closest_vehicle(p[1], p[2], p[3] + 1.0, NEAR_DIST)
            if occ ~= nil and is_live(occ) then
                -- the neighbour's car (same model next door): not in this spot, place ours
                local ox, oy = coords(occ)
                if ox ~= nil and dist2(ox, oy, p[1], p[2]) > 1.5 * 1.5 then occ = nil end
            end
            local blocked = false
            if occ ~= nil and (occ == mine or friendly[occ] ~= nil or is_live(occ) or vice_id_of(occ) ~= nil) then
                blocked = true -- player's car or a Vice Garage vehicle on the road: leave it alone
                occ = nil
            end
            if not blocked then
                if type(q) == "table" then
                    if not own then
                        -- not ours (any more): the stored car waits, nothing is touched in its spot
                    elseif occ == nil then
                        -- never drop a stored car on the player's head
                        if dist2(px, py, p[1], p[2]) > 2.5 * 2.5 and jobs() < MAX_JOBS then
                            spawns[i] = { i = i, m = q.m, p = q.p, step = "model", t = 0.0, asked = false, z = p[3] }
                        end
                    else
                        local m = model_of(occ)
                        if m ~= nil and norm_model(m) == norm_model(q.m) then
                            -- our own stored car is already there (script reloaded): adopt it
                            call("ENTITY::SET_ENTITY_AS_MISSION_ENTITY", "h,b,b->", occ, true, true)
                            call("VEHICLE::SET_VEHICLE_HAS_BEEN_OWNED_BY_PLAYER", "h,b->", occ, true)
                            apply_paint(occ, q.p)
                            live[i] = occ
                            -- not centred (spots were moved): put it straight into its spot
                            local ox, oy = coords(occ)
                            if ox ~= nil and dist2(ox, oy, p[1], p[2]) > 0.5 * 0.5 then
                                local g = ground(p[1], p[2], p[3] + 2.0) or p[3]
                                call("ENTITY::SET_ENTITY_COORDS_NO_OFFSET", "h,v3,b,b,b,f32->", occ, p[1], p[2], g + 0.5, false, false, false, 0.0)
                                call("ENTITY::SET_ENTITY_HEADING", "h,f32->", occ, p[4])
                                call("VEHICLE::SET_VEHICLE_ON_GROUND_PROPERLY", "h,b,i32,b->b", occ, true, 0, true)
                            end
                            log(string.format("spot %d: %s adopted", i, tostring(q.m)))
                        elseif speed_of(occ) < 1.0 and clean_try[occ] == nil then
                            remove_other(i, occ, "a parked car that blocked the spot")
                        end
                    end
                elseif occ ~= nil and speed_of(occ) < 1.0 and clean_try[occ] == nil then
                    -- NPC clean-up: no other car may stand or park in a spot of the garage
                    remove_other(i, occ, "an NPC car")
                end
            end
        end
    end

    -- NPC sweep: every vehicle in the lot standing in a spot that is not ours
    if not spawning then return end
    local reach = 0.0
    for i = 1, #spots do
        reach = math.max(reach, math.sqrt(dist2(spots[i][1], spots[i][2], cx, cy)))
    end
    -- the whole lot is closed to NPC traffic (user 2026-12-30): any other car inside it, parked or
    -- driving (also on the ring road), leaves. A few per round so a queue at an entrance clears fast.
    local r = reach + NEAR_DIST
    local gone = 0
    for _, v in vehicles_near(cx, cy, spots[1][3], r) do
        if gone >= 12 then break end
        if v ~= mine and friendly[v] == nil and clean_try[v] == nil and not is_live(v) and vice_id_of(v) == nil then
            local vx, vy = coords(v)
            if vx ~= nil and dist2(vx, vy, cx, cy) <= r * r then
                clean_try[v] = 25
                if not player_on(v) then
                    discard(v)
                    gone += 1
                    log(string.format("removed an NPC car from the lot (%.0f m from the centre)", math.sqrt(dist2(vx, vy, cx, cy))))
                end
            end
        end
    end
end

-- ---------------------------------------------------------------- menu

load()

local bridge = MenuBridge.new()
local page = bridge:add_menu("parking_garage", "Parking Garage", "Turn a parking lot into your own 64-spot car lot")

local function update_status()
    local head
    local own = owned()
    if not vice_installed() then
        head = string.format("%d / %d spots, %d cars parked", #spots, MAX_SPOTS, parked_count())
    elseif own == true then
        head = string.format("Roundabout Garage: yours - %d / %d spots, %d cars parked", #spots, MAX_SPOTS, parked_count())
    else
        head = string.format("Roundabout Garage: not bought yet (Vice Imo, $%d) - %d / %d spots", GARAGE_PRICE, #spots, MAX_SPOTS)
    end
    page:set_label("status", "Status: " .. head)
    bridge:sync()
end

page:add_toggle("on", "Parking Garage on", "Show stored cars and park cars in your spots", enabled, function(v: boolean)
    enabled = v
    vise.storage.set("enabled", v)
end)
page:add_action("park", "Park my car", "Save the car you sit in to the nearest free spot", function() pending = "park" end)
page:add_action("mark", "Mark a spot here (F7)", "Use the car (or you) as a new spot", function() pending = "mark" end)
page:add_action("row", "Row start / end (F8)", "In the first stall, then in the last stall of the row", function() pending = "row" end)
page:add_action("undo", "Undo last spot", "Remove the last marked spot", function() pending = "undo" end)
page:add_action("clear", "Clear all spots", "Remove all spots and stored cars", function() pending = "clear" end)
page:add_action("fill", "Park 20 random cars", "Fill free spots with 20 random cars", function() pending = "fill" end)
page:add_action("status", "Status", "Spots and parked cars in the lot", function() pending = "status" end)
bridge:sync(true)
update_status()

-- Other scripts (and the offline tests) can run the same actions: vise.events.emit("parking_garage", "park")
vise.events.on("parking_garage", function(what: any)
    if type(what) == "string" then pending = what end
end)

-- Bundle Vice asks this before offering fake papers for a car: true = one of our parked cars.
if type(vise.exports) == "table" and type(vise.exports.provide) == "function" then
    vise.exports.provide("parking_garage.mine", function(h: any): boolean
        if type(h) ~= "string" then return false end
        return is_live(h)
    end)
end

-- ---------------------------------------------------------------- spot number signs
-- A real 3D sign (add-on prop pg_sign_NN, built by tools/make_signs.py, mods\stream\addon, read at game
-- start) stands on the middle of each wheel stop: the curb in front of the car's nose, numbers facing the car.
local SIGN_AHEAD = 3.1 -- sign post: just behind the wheel stop, on the kerb (from the spot centre along the nose, m)
local SIGN_NEAR = SPAWN_DIST -- signs stand while the player is this close to the lot (m), like the cars
local signs: { [number]: any } = {}
local sign_clock = 0.0
local sign_warned = false

local function sign_at(i: number): (number, number, number, number)
    local p = spots[i]
    local x, y = p[1] - math.sin(p[4]) * SIGN_AHEAD, p[2] + math.cos(p[4]) * SIGN_AHEAD
    return x, y, ground(x, y, p[3] + 2.0) or p[3], p[4] + math.pi -- the prop's front (+y) looks at the car
end

-- Add-on props have no usable collision: an invisible stock bollard stands in the same place.
local POST_MODEL = vise.mm3_64("prop_am_bollard_01a")

local function sign_put(h: string, i: number, post: boolean)
    local x, y, z, hd = sign_at(i)
    call("ENTITY::SET_ENTITY_AS_MISSION_ENTITY", "h,b,b->", h, true, true)
    call("ENTITY::SET_ENTITY_COORDS_NO_OFFSET", "h,v3,b,b,b,f32->", h, x, y, z, false, false, false, 0.0)
    call("ENTITY::SET_ENTITY_HEADING", "h,f32->", h, hd)
    call("ENTITY::FREEZE_ENTITY_POSITION", "h,b->", h, true)
    if post then call("ENTITY::SET_ENTITY_VISIBLE", "h,b->", h, false) end
end

-- The stock "reserved parking" signs in front of City Hall (the disabled bays are our spots 1-4): hidden while
-- our signs stand. CREATE_MODEL_HIDE "v3,f32,u64,b,b->" / REMOVE_MODEL_HIDE "v3,f32,u64,b->" from their handlers
-- (RVA 0x3C06BC0 / 0x3C11140: pos, radius, model, flag[, flag]). Model found 2026-12-30 by a ray at the pole.
local HIDE_AT = { -974.4, -2161.15, 3.0, 12.0 }
local HIDE_MODELS = { "prop_am_sign_reg_parking_reserved_01a", "prop_am_sign_reg_parking_reserved_02a",
    "prop_am_sign_reg_parking_reserved_03a", "prop_am_sign_reg_parking_reserved_04a" }
local hidden = false

local function hide_stock_signs(on: boolean)
    if on == hidden then return end
    hidden = on
    for _, n in HIDE_MODELS do
        if on then
            call("ENTITY::CREATE_MODEL_HIDE", "v3,f32,u64,b,b->", HIDE_AT[1], HIDE_AT[2], HIDE_AT[3], HIDE_AT[4], vise.mm3_64(n), true, false)
        else
            call("ENTITY::REMOVE_MODEL_HIDE", "v3,f32,u64,b->", HIDE_AT[1], HIDE_AT[2], HIDE_AT[3], HIDE_AT[4], vise.mm3_64(n), false)
        end
    end
end

local function clear_signs()
    for _, s in signs do
        for _, h in { s.h, s.post } do
            if exists(h) then
                call("ENTITY::SET_ENTITY_AS_MISSION_ENTITY", "h,b,b->", h, true, true)
                call("OBJECT::DELETE_OBJECT", "buf->", buffer.fromstring(h))
            end
        end
    end
    table.clear(signs)
    hide_stock_signs(false)
end

-- One object of a spot (the sign or its post): take it over where it stands, else load and make it.
-- The create call gives no handle: it is looked for where it was asked for.
local function keep(s: any, key: string, model: any, i: number, radius: number)
    if s[key] ~= nil and not exists(s[key]) then s[key] = nil end
    if s[key] ~= nil then return end
    local x, y, z = sign_at(i)
    for _, mission in { true, false } do
        local okf, h = call("OBJECT::GET_CLOSEST_OBJECT_OF_TYPE", "v3,f32,u64,u64,b->h", x, y, z, radius, model, 0, mission)
        if okf and exists(h) then
            s[key] = h
            sign_put(h, i, key == "post")
            return
        end
    end
    local _, loaded = call("STREAMING::HAS_MODEL_LOADED", "u64->b", model)
    if loaded ~= true then
        call("STREAMING::REQUEST_MODEL", "u64->", model)
    elseif sign_clock - s["asked_" .. key] > 6.0 then
        s["asked_" .. key] = sign_clock
        call("VISE::_CREATE_OBJECT", "u64,v3,b->i32", model, x, y, z, false)
    end
end

-- Called each 0.4 s round. Each spot's sign has its own model, so nothing is mixed up; signs and posts
-- left by a reloaded script are taken over.
local function step_signs(dt: number, near: boolean)
    sign_clock += dt
    if not near or owned() == false then
        if next(signs) ~= nil or hidden then clear_signs() end
        return
    end
    hide_stock_signs(true)
    for i = 1, math.min(#spots, MAX_SPOTS) do
        local s = signs[i]
        if s == nil then
            s = { h = nil, post = nil, asked_h = -100.0, asked_post = -100.0, model = vise.mm3_64(string.format("pg_sign_%02d", i)) }
            signs[i] = s
            -- spots renumbered (2026-12-30): another number's sign left on this spot by the last run goes
            local x, y, z = sign_at(i)
            for j = 1, MAX_SPOTS do
                if j ~= i then
                    local okf, h = call("OBJECT::GET_CLOSEST_OBJECT_OF_TYPE", "v3,f32,u64,u64,b->h", x, y, z, 1.0, vise.mm3_64(string.format("pg_sign_%02d", j)), 0, true)
                    if okf and exists(h) then call("OBJECT::DELETE_OBJECT", "buf->", buffer.fromstring(h)) end
                end
            end
        end
        if (s.h == nil or s.post == nil or not exists(s.h) or not exists(s.post))  then
            local okv, valid = call("STREAMING::IS_MODEL_VALID", "u64->b", s.model)
            if not okv or valid ~= true then
                if not sign_warned then
                    sign_warned = true
                    log("spot sign props are not loaded: restart the game (mods\\stream\\addon is read at game start)")
                end
                return
            end
            keep(s, "h", s.model, i, 3.0)
            keep(s, "post", POST_MODEL, i, 0.4)
        end
    end
end

-- ---------------------------------------------------------------- tick

vise.on_tick(function(dt: number)
    bridge:poll()
    if not N.available() then return end

    if pending ~= nil then
        local what = pending
        pending = nil
        if what == "park" then
            do_park()
            update_status()
        elseif what == "mark" then
            mark_here()
            update_status()
        elseif what == "row" then
            row_mark()
            update_status()
        elseif what == "undo" then
            undo_spot()
            update_status()
        elseif what == "clear" then
            clear_spots()
            update_status()
        elseif what == "fill" then
            fill_random(20)
            update_status()
        elseif what == "status" then
            if owned() == false then
                notify(string.format("Roundabout Garage is not yours yet: buy it in Vice Imo (phone) for $%d", GARAGE_PRICE))
            else
                notify(string.format("%d / %d spots, %d cars parked", #spots, MAX_SPOTS, parked_count()))
            end
        end
    end

    if not enabled then
        if gen_off then generators(true) end
        last_car = nil
        if next(signs) ~= nil then clear_signs() end
        return
    end

    if vise.input.just_pressed(KEY_MARK) then
        mark_here()
        update_status()
    end
    if vise.input.just_pressed(KEY_ROW) then
        row_mark()
        update_status()
    end

    step_spawn(dt)

    -- auto-park: the player got out of a car that stands in a free spot
    local now = my_vehicle()
    if now == nil and last_car ~= nil then
        do_park(last_car, true)
        update_status()
    end
    last_car = now

    gen_t += dt
    if gen_t >= GEN_EVERY then
        gen_t = 0.0
        generators(false)
    end

    tick_acc += dt
    if tick_acc < 0.4 then return end
    tick_acc = 0.0
    local ped, cx, cy = player(), lot_center()
    local px, py
    if ped ~= nil then px, py = coords(ped) end
    step_signs(0.4, px ~= nil and py ~= nil and cx ~= nil and cy ~= nil and dist2(px, py, cx, cy) < SIGN_NEAR * SIGN_NEAR)
    maintain()
end)

log(string.format("loaded (%d spots, %d cars parked; VISE Menu > Parking Garage, F7 mark spot, F8 row)", #spots, parked_count()))
