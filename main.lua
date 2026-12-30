-- Horizon: main screen. build.py replaces the LAYOUT line with sizes for each band.
-- The screen is only touched when the band reports a new value. The one timer
-- runs for a few seconds after the screen wakes, and only while it is raining.
local lvgl = require("lvgl")
local dataman = require("dataman")
local DIR = SCRIPT_PATH or "/"
local HIDDEN = lvgl.FLAG.HIDDEN
local LOW = 20 -- below this the battery turns red, unless charging
local DROPS, FRAME, SECONDS = 14, 50, 4 -- rain: drops, ms per frame, how long it falls

-- Xiaomi weather codes that mean rain, sleet or a storm
local RAIN = { [301] = true }
for _, r in ipairs { { 3, 12 }, { 19, 19 }, { 21, 25 } } do
    for code = r[1], r[2] do RAIN[code] = true end
end

local G --@LAYOUT@

local root = lvgl.Object(nil, {
    x = 0, y = 0, w = G.w, h = G.h, bg_color = 0, bg_opa = lvgl.OPA(100),
    border_width = 0, pad_all = 0, radius = 0,
})
root:clear_flag(lvgl.FLAG.SCROLLABLE)
root:clear_flag(lvgl.FLAG.CLICKABLE)
root:add_flag(lvgl.FLAG.EVENT_BUBBLE) -- lets long-press and swipes reach the band

local function image(name)
    return { o = root:Image { src = DIR .. name .. ".png", x = 0, y = 0 }, name = name, on = true }
end

-- only talk to lvgl when something really changed
local function put(i, name, x, y)
    if i.name ~= name then i.o:set { src = DIR .. name .. ".png" }; i.name = name end
    if i.x ~= x or i.y ~= y then i.o:set { x = x, y = y }; i.x, i.y = x, y end
    if not i.on then i.o:clear_flag(HIDDEN); i.on = true end
end

local function hide(i)
    if i.on then i.o:add_flag(HIDDEN); i.on = false end
end

-- draw a centred row; numbers in `names` are gaps in pixels. Returns the first x.
local function row(slots, names, y)
    local total = 0
    for _, n in ipairs(names) do total = total + (type(n) == "number" and n or G.width[n]) end
    local x, s = (G.w - total) // 2, 0
    local first = x
    for _, n in ipairs(names) do
        if type(n) == "number" then
            x = x + n
        else
            s = s + 1
            put(slots[s], n, x, y)
            x = x + G.width[n]
        end
    end
    for k = s + 1, #slots do hide(slots[k]) end
    return first
end

local function slots(n, name)
    local t = {}
    for k = 1, n do t[k] = image(name) end
    return t
end

local st = { hour = 0, minute = 0, day = 1, month = 1, week = 0, battery = 100, charge = 0, weather = 99 }
local sky = image("bg0")

-- rain sits between the sky and the text
local shade = root:Object {
    x = 0, y = G.y.sky, w = G.w, h = G.y.battery - G.y.sky, radius = 0,
    bg_color = 0x040812, bg_opa = lvgl.OPA(30), border_width = 0, pad_all = 0,
}
shade:clear_flag(lvgl.FLAG.CLICKABLE)
shade:clear_flag(lvgl.FLAG.SCROLLABLE)
shade:add_flag(lvgl.FLAG.EVENT_BUBBLE)
shade:add_flag(HIDDEN)
local drops = {}
for k = 1, DROPS do
    local near = k % 2
    drops[k] = { i = image("rain" .. near), near = near, y = math.random(G.y.sky, G.horizon - G.drop),
        x = math.random(0, G.w), v = G.drop * (near == 1 and 11 or 7) // 10 }
    hide(drops[k].i)
end

local function ground(x) -- height of the curved horizon at x
    local d = x - G.w // 2
    return G.horizon + d * d // (2 * G.radius)
end

local function fall()
    for _, d in ipairs(drops) do
        d.y, d.x = d.y + d.v, d.x - d.v // 8
        if d.y + G.drop > ground(d.x) then
            d.x, d.y = math.random(0, G.w + G.w // 8), G.y.sky - math.random(0, G.drop * 2)
        end
        put(d.i, "rain" .. d.near, d.x, d.y)
    end
end

local ticks, timer = 0, nil
timer = lvgl.Timer { period = FRAME, paused = true, cb = function()
    ticks = ticks + 1
    fall()
    if ticks * FRAME >= SECONDS * 1000 then timer:pause() end -- drops stay on screen, still
end }
timer:pause()

local function draw_rain()
    if RAIN[st.weather] then
        shade:clear_flag(HIDDEN)
        ticks = 0
        fall()
        timer:resume()
    else
        timer:pause()
        shade:add_flag(HIDDEN)
        for _, d in ipairs(drops) do hide(d.i) end
    end
end

pageOnPause = function() timer:pause() end
pageOnResume = function() draw_rain() end

local hours, minutes = slots(2, "h0"), slots(2, "m0")
local date, batt = slots(6, "d0"), slots(5, "n0")
local fill = root:Object {
    x = 0, y = 0, w = 1, h = G.fill.h, radius = G.fill.r,
    bg_color = 0xFFFFFF, bg_opa = lvgl.OPA(100), border_width = 0, pad_all = 0,
}
fill:clear_flag(lvgl.FLAG.CLICKABLE)
fill:add_flag(lvgl.FLAG.EVENT_BUBBLE)

local function draw_sky()
    local s = st.section
    if not s then -- until the band reports its own time-of-day value
        local h = st.hour
        s = h < 5 and 0 or h < 6 and 1 or h < 8 and 2 or h < 11 and 3 or h < 14 and 4
            or h < 16 and 5 or h < 17 and 6 or h < 19 and 7 or 8
    end
    put(sky, "bg" .. s, 0, G.y.sky)
end

local function draw_hours()
    row(hours, { "h" .. st.hour // 10, "h" .. st.hour % 10 }, G.y.hour)
    draw_sky()
end

local function draw_minutes()
    row(minutes, { "m" .. st.minute // 10, "m" .. st.minute % 10 }, G.y.minute)
end

local function draw_date()
    row(date, { "w" .. st.week, G.gap, "d" .. st.day // 10, "d" .. st.day % 10, "ds",
        "d" .. st.month // 10, "d" .. st.month % 10 }, G.y.date)
end

local function draw_battery()
    local v = st.battery
    local charging = st.charge ~= 0
    local c = charging and "y" or v < LOW and "r" or "n" -- yellow, red, normal
    local names = { c .. "i", G.igap }
    for digit in tostring(v):gmatch("%d") do names[#names + 1] = c .. digit end
    names[#names + 1] = c .. "p"
    local x = row(batt, names, G.y.battery)
    if charging then
        fill:add_flag(HIDDEN)
    else
        fill:set {
            x = x + G.fill.x, y = G.y.battery + G.fill.y,
            w = math.max(2, G.fill.w * v // 100), bg_color = G.color[c],
        }
        fill:clear_flag(HIDDEN)
    end
end

-- values arrive as fixed point: real value * 256
local function bind(source, key, low, high, draw)
    pcall(dataman.subscribe, source, root, function(_, raw)
        local v = type(raw) == "number" and raw // 256
        if not v or v < low or v > high or st[key] == v then return end
        st[key] = v
        draw()
    end)
end

draw_hours(); draw_minutes(); draw_date(); draw_battery()
bind("timeHour", "hour", 0, 23, draw_hours)
bind("timeMinute", "minute", 0, 59, draw_minutes)
bind("miscTimeSection", "section", 0, 8, draw_sky)
bind("dateWeek", "week", 0, 6, draw_date)
bind("dateDay", "day", 1, 31, draw_date)
bind("dateMonth", "month", 1, 12, draw_date)
bind("systemStatusBattery", "battery", 0, 100, draw_battery)
bind("systemStatusCharge", "charge", 0, 255, draw_battery)
bind("weatherCurrentWeather", "weather", 0, 999, draw_rain)
