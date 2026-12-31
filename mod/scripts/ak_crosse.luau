-- AK (Kozlov KZ-59): removes / puts back the stock when the weapon wheel asks for it (ak_roue.luau)
-- A removed stock stays stored on the weapon.
-- "None" must have been bought once on this AK: it is attached in place of the stock and
-- closes the back of the weapon. A "None" picked at the shop can only be changed at the shop.
-- To remove it: put the stock back in game, then delete this file from the scripts folder.

local AK = 0x5DD5E66D
local KIT_SLOT = 0x055BAF0C
local STOCK_SLOT = 0x86E3A25B
local TAG = "[AKCROSSE] "
local SANS = 0x3A32A110 -- the official empty stock, sold as "None" at the shop (ak_sans_crosse.luau)
local OLD_SANS = 0xFE9AB337 -- first attempt, no longer used

type Part = { item: number, on: boolean, rec: buffer }

-- Each AK has its own flag: true when the wheel, not the shop, attached "None"
local OLD_MARK = "sans_par_combinaison" -- old flag, shared by every AK

local function log(text: string)
    vise.log(TAG .. text)
end

local function call(name: string, sig: string, ...: any): (boolean, any)
    return pcall(vise.native.call, name :: any, sig, ...)
end

local function children(inv: number, parent: buffer, slot: number): { Part }
    local result: { Part } = {}
    local ok, count = call("INVENTORY::INVENTORY_GET_CHILDREN_IN_SLOT_COUNT", "i32,buf,u32->i32", inv, parent, slot)
    if not ok or type(count) ~= "number" then
        return result
    end
    for i = 0, math.min(count, 16) - 1 do
        local rec = buffer.create(128)
        local got_ok, got = call("INVENTORY::_INVENTORY_GET_CHILDREN_IN_SLOT_ITEM",
            "i32,buf,u32,i32,buf->b", inv, parent, slot, i, rec)
        if got_ok and got then
            table.insert(result, {
                item = buffer.readu32(rec, 0x10),
                on = buffer.readu8(rec, 0x28) ~= 0,
                rec = rec,
            })
        end
    end
    return result
end

-- The stocks of this AK, or nil
local function read_stocks(guid: buffer): (number?, { Part }?)
    if not vise.native.available() then
        return nil, nil
    end
    local ok_ped, ped = call("PLAYER::PLAYER_PED_ID", "->h")
    if not ok_ped or not vise.native.handle_valid(ped) then
        return nil, nil
    end
    local ok_inv, inv = call("INVENTORY::_INVENTORY_GET_INVENTORY_ID_FROM_PED", "h->i32", ped)
    if not ok_inv or type(inv) ~= "number" then
        return nil, nil
    end
    local weapon = buffer.create(128)
    local ok_rec, found = call("INVENTORY::INVENTORY_GET_INVENTORY_ITEM", "i32,buf,buf,b->b", inv, guid, weapon, false)
    if not ok_rec or not found or buffer.readu32(weapon, 0x10) ~= AK then
        return nil, nil
    end
    for _, kit in children(inv, weapon, KIT_SLOT) do
        if kit.on then
            local stocks = children(inv, kit.rec, STOCK_SLOT)
            if #stocks == 0 then
                return nil, nil
            end
            return inv, stocks
        end
    end
    return nil, nil
end

local function mounted(stocks: { Part }): Part?
    for _, part in stocks do
        if part.on then
            return part
        end
    end
    return nil
end

local function set_mounted(inv: number, part: Part, on: boolean): boolean
    local ok, why = call("INVENTORY::_INVENTORY_EQUIP_ITEM_WITH_GUID", "i32,buf,b,u32->i32", inv, part.rec, on, 0)
    if not ok then
        log("erreur : " .. tostring(why))
    end
    return ok
end

local function hex(guid: buffer): string
    return string.format("%08X%08X%08X%08X", buffer.readu32(guid, 0), buffer.readu32(guid, 4),
        buffer.readu32(guid, 8), buffer.readu32(guid, 12))
end

-- The AK carried by the character, in hand or on the back. Never an AK from the trunk or the safehouse.
-- With two different AKs on the character, there is no telling which one the wheel shows: none.
local HANDS_AND_BACK = { 0, 1, 9, 10 }
local known_ak: buffer? = nil
local function find_ak(): buffer?
    local ok_ped, ped = call("PLAYER::PLAYER_PED_ID", "->h")
    if not ok_ped or not vise.native.handle_valid(ped) then
        return nil
    end
    local ok_inv, inv = call("INVENTORY::_INVENTORY_GET_INVENTORY_ID_FROM_PED", "h->i32", ped)
    if not ok_inv or type(inv) ~= "number" then
        return nil
    end
    local function item_of(guid: buffer): number?
        local rec = buffer.create(128)
        local ok, found = call("INVENTORY::INVENTORY_GET_INVENTORY_ITEM", "i32,buf,buf,b->b", inv, guid, rec, false)
        return if ok and found == true then buffer.readu32(rec, 0x10) else nil
    end
    local ak: buffer? = nil
    local other = false
    for _, point in HANDS_AND_BACK do
        local guid = buffer.create(16)
        call("WEAPON::GET_PED_WEAPON_GUID_AT_ATTACH_POINT", "h,buf,i32,b->b", ped, guid, point, false)
        local item = item_of(guid)
        if item == AK then
            if ak and hex(ak) ~= hex(guid) then
                known_ak = nil
                return nil
            end
            ak = guid
        elseif item and point >= 9 then
            other = true -- another long gun on the back
        end
    end
    if ak or other then
        known_ak = ak
    elseif known_ak and item_of(known_ak) ~= AK then
        known_ak = nil
    end
    return known_ak -- nothing visible (in a car for example): the last AK carried
end

local function marked(guid: buffer): boolean
    return vise.storage.get("roue_" .. hex(guid)) == true
end

local function mark(guid: buffer, on: boolean)
    if on then
        vise.storage.set("roue_" .. hex(guid), true)
    else
        vise.storage.remove("roue_" .. hex(guid))
    end
end

local function find_part(stocks: { Part }, item: number): Part?
    for _, part in stocks do
        if part.item == item then
            return part
        end
    end
    return nil
end

-- The last attached stock if it is still there, otherwise the first real stock
local function real_stock(guid: buffer, stocks: { Part }): Part?
    local wanted = vise.storage.get("crosse_" .. hex(guid)) or vise.storage.get("last_stock")
    local target: Part? = nil
    for _, part in stocks do
        if part.item ~= SANS and part.item ~= OLD_SANS and (target == nil or part.item == wanted) then
            target = part
        end
    end
    return target
end

-- Removes what is attached, then attaches the wanted part. Returns what the weapon really has afterwards.
local function swap(guid: buffer, inv: number, current: Part?, item: number): number?
    if current then
        set_mounted(inv, current, false)
        vise.wait(0)
    end
    local _, stocks = read_stocks(guid)
    local part = if stocks then find_part(stocks, item) else nil
    if part and not part.on then
        set_mounted(inv, part, true)
    end
    vise.wait(150)
    local _, after = read_stocks(guid)
    local now = if after then mounted(after) else nil
    return if now then now.item else nil
end

local function toggle()
    local guid = find_ak()
    if guid == nil then
        return
    end
    local inv, stocks = read_stocks(guid)
    if inv == nil or stocks == nil then
        return
    end
    local current = mounted(stocks)
    local empty = current ~= nil and (current.item == SANS or current.item == OLD_SANS)
    if empty and not marked(guid) then
        return -- "None" picked at the shop: the stock is put back at the shop
    end
    if current and not empty then
        -- Remove: "None" takes its place. Not bought yet: nothing is touched (otherwise, a hole)
        if find_part(stocks, SANS) == nil then
            return
        end
        vise.storage.set("crosse_" .. hex(guid), current.item)
        mark(guid, true)
        if swap(guid, inv, current, SANS) ~= SANS then
            mark(guid, false)
            log("erreur : la crosse n'a pas ete retiree")
        end
        return
    end
    -- Put back
    local target = real_stock(guid, stocks)
    if target then
        if swap(guid, inv, current, target.item) == target.item then
            mark(guid, false)
        else
            log("erreur : la crosse n'a pas ete remise")
        end
    end
end

-- For the wheel script (ak_roue.luau)
local busy, wanted = false, false

local function status(): { [string]: any }
    local guid = find_ak()
    if guid == nil then
        return { found = false }
    end
    local _, stocks = read_stocks(guid)
    if stocks == nil then
        return { found = false }
    end
    local current = mounted(stocks)
    local empty = current ~= nil and (current.item == SANS or current.item == OLD_SANS)
    if empty and vise.storage.get(OLD_MARK) == true then
        mark(guid, true) -- removed by the wheel before each AK had its own flag
        vise.storage.remove(OLD_MARK)
    end
    return {
        found = true,
        owned = find_part(stocks, SANS) ~= nil,                          -- "None" bought: the stock can come off
        stock = current ~= nil and not empty,                            -- a real stock is attached
        locked = empty and not marked(guid),           -- "None" picked at the shop
        can_refit = real_stock(guid, stocks) ~= nil,
        busy = busy or wanted,
    }
end

vise.exports.provide("ak_crosse.status", status)
vise.exports.provide("ak_crosse.toggle", function()
    if not busy and not wanted then
        wanted = true
        return true
    end
    return false
end)

vise.on_tick(function()
    if not wanted or busy then
        return
    end
    busy, wanted = true, false
    local ok, err = pcall(toggle)
    if not ok then
        log("erreur : " .. tostring(err))
    end
    busy = false
end)

-- Follows the carried AK. A real stock attached again at the shop clears its flag: a "None" bought later
-- will be the shop's one.
vise.on_tick(function()
    vise.wait(500)
    if busy or wanted or not vise.native.available() then
        return
    end
    local guid = find_ak()
    if guid == nil or not marked(guid) then
        return
    end
    local _, stocks = read_stocks(guid)
    local current = if stocks then mounted(stocks) else nil
    if not busy and current and current.item ~= SANS then
        mark(guid, false)
    end
end)
