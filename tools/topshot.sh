#!/bin/sh
# sh topshot.sh CX CY CAMZ OUT.png [GROUNDZ] : straight-down script-camera shot (game must be in front).
# Scale: m/px = 2*(CAMZ-GROUNDZ)*tan(30 deg)/1080; world_x = CX + (u-960)*S, world_y = CY - (v-540)*S.
S=/c/Users/cbuch/AppData/Local/VODKA/scripts/_rg_probe.luau
cat > $S <<LUA
local N = vise.native
local function call(n, s, ...) return pcall(N.call, n, s, ...) end
local cam, t, step = nil, 0.0, 0
vise.on_tick(function(dt)
    if not N.available() or step >= 3 then return end
    t += dt
    if step == 0 then
        local _, c = call("CAMERA::CREATE_CAMERA", "u32,b->i32", vise.joaat("DEFAULT_SCRIPTED_CAMERA"), true)
        cam = c
        call("CAMERA::SET_CAM_COORD", "i32,v3,b->", cam, $1, $2, $3, false)
        call("CAMERA::SET_CAM_ROT", "i32,v3,i32,b->", cam, -math.pi / 2, 0, 0, 2, false)
        call("CAMERA::SET_CAM_FOV", "i32,f32->", cam, 60.0)
        call("CAMERA::SET_CAM_ACTIVE", "i32,b->", cam, true)
        call("CAMERA::RENDER_SCRIPT_CAMS", "b,b,i32,b,b,i32->", true, false, 0, true, false, 0)
        step, t = 1, 0
    elseif step == 1 then
        call("STREAMING::SET_FOCUS_POS_AND_VEL", "v3,v3->", $1, $2, 2.3, 0, 0, 0)
        if t > 10 then step = 2 end
    elseif step == 2 then
        call("CAMERA::RENDER_SCRIPT_CAMS", "b,b,i32,b,b,i32->", false, false, 0, true, false, 0)
        call("CAMERA::DESTROY_CAM", "i32,b->", cam, false)
        call("STREAMING::CLEAR_FOCUS", "->")
        step = 3
    end
end)
LUA
sleep 8
powershell -NoProfile -File 'C:\Users\cbuch\AppData\Local\Temp\winshot.ps1' "$4" >/dev/null   # works with the game in the background
sleep 5
rm -f $S
