-- Puts the added magazines on sale: for the AK and the Kozlov Hind, 75 drums, 75 U-shaped magazines and 150 double drums;
-- for the Duke 556 and the Vom Feuer VF-G1, 60 wide magazines, 75 drums and 150 double drums;
-- for the AdB FRA, 45 wide magazines, 60 drums and 100 double drums.
-- To add one: one line in DRUMS here, and one in the plugin's MAGS.
-- Needs the ak_tambours.asi plugin, which creates the magazines, and the models in mods\stream.
-- After a save is loaded, the plugin repairs the drum read from it; this script then takes it off and
-- puts it back on once, so that the weapon is rebuilt with it.
-- It also tells the plugin which magazine is on the AK in hand: the reload animations go with it.
-- Nothing is written to the game files.
-- To remove it: take the drums off, save, close the game, then delete this file and ak_tambours.asi.

local TAG = "[AKTAMBOUR] "
local DRUMS = {
    { item = 0x87F4712E, like = 0x9B29FE0B, kind = "tambour", poly = false, price = 900, size = 75 },
    { item = 0x9EFE9441, like = 0x5376EE76, kind = "tambour", poly = true, price = 750, size = 75 },
    { item = 0xBD187624, like = 0x9B29FE0B, kind = "courbe", poly = false, price = 1100, size = 75 },
    { item = 0x8B46F83B, like = 0x5376EE76, kind = "courbe", poly = true, price = 950, size = 75 },
    { item = 0x88A72C6C, like = 0x9B29FE0B, kind = "double", poly = false, price = 1800, size = 150 },
    { item = 0xB07A3E19, like = 0x5376EE76, kind = "double", poly = true, price = 1500, size = 150 },
    -- Duke 556
    { item = 0xB449C107, like = 0xE353389D, kind = "large", poly = false, price = 450, size = 60 },
    { item = 0xBA583229, like = 0xD5149C20, kind = "large", poly = true, price = 380, size = 60 },
    { item = 0xF75464F9, like = 0xE353389D, kind = "tambour", poly = false, price = 900, size = 75 },
    { item = 0xE8E495C3, like = 0xD5149C20, kind = "tambour", poly = true, price = 750, size = 75 },
    { item = 0xBE5C4DDE, like = 0xE353389D, kind = "double", poly = false, price = 1800, size = 150 },
    { item = 0xA2069B7E, like = 0xD5149C20, kind = "double", poly = true, price = 1500, size = 150 },
    -- Vom Feuer VF-G1
    { item = 0xEADC70CA, like = 0x1A860E8D, kind = "large", poly = false, price = 450, size = 60 },
    { item = 0xF0AD49EF, like = 0x24782271, kind = "large", poly = true, price = 380, size = 60 },
    { item = 0xE2B7007F, like = 0x1A860E8D, kind = "tambour", poly = false, price = 900, size = 75 },
    { item = 0xAEF0F9F7, like = 0x24782271, kind = "tambour", poly = true, price = 750, size = 75 },
    { item = 0xA42E7401, like = 0x1A860E8D, kind = "double", poly = false, price = 1800, size = 150 },
    { item = 0x8B068C61, like = 0x24782271, kind = "double", poly = true, price = 1500, size = 150 },
    -- Hillinger Heathen
    { item = 0xE426FF44, like = 0x06B773C3, kind = "large", poly = false, price = 450, size = 60 },
    { item = 0x98168F53, like = 0x98901776, kind = "large", poly = true, price = 380, size = 60 },
    { item = 0xB3EB3AD1, like = 0x06B773C3, kind = "tambour", poly = false, price = 900, size = 75 },
    { item = 0xDBE058B6, like = 0x98901776, kind = "tambour", poly = true, price = 750, size = 75 },
    -- AdB FRA
    { item = 0xC7280175, like = 0xAB6499DC, kind = "large", poly = false, price = 400, size = 45 },
    { item = 0xB13A0C7D, like = 0xAB6499DC, kind = "large", poly = true, price = 340, size = 45 },
    { item = 0xAB41837F, like = 0xAB6499DC, kind = "tambour", poly = false, price = 850, size = 60 },
    { item = 0x94A65C57, like = 0xAB6499DC, kind = "tambour", poly = true, price = 700, size = 60 },
    { item = 0xE6A8A36D, like = 0xAB6499DC, kind = "double", poly = false, price = 1500, size = 100 },
    { item = 0xE4BD4012, like = 0xAB6499DC, kind = "double", poly = true, price = 1250, size = 100 },
}

local CODES: { [string]: { string } } = {
    en = { "en" },
    fr = { "fr" },
    de = { "de" },
    it = { "it" },
    es = { "es", "es-es", "es_es" },
    pt = { "pt", "br", "pt-br", "pt_br", "ptbr" },
    pl = { "pl" },
    ru = { "ru" },
    ko = { "ko", "kr", "ko-kr" },
    zht = { "zh-tw", "zh_tw", "zhtw", "tw", "zht", "cht", "zh-hant", "zh_hant", "zh", "ch", "tc", "zh-t", "cn-t" },
    ja = { "ja", "jp", "ja-jp" },
    esmx = { "es-mx", "es_mx", "esmx", "mx", "es-419" },
    zhs = { "zh-cn", "zh_cn", "zhcn", "cn", "zhs", "chs", "zh-hans", "zh_hans", "sc", "zh-s" },
}
-- The game gives its language as the hash of its short name: "fr", "en", "de"...
local function lang_of(code: any): string?
    if type(code) ~= "number" then
        return nil
    end
    for name, list in CODES do
        for _, short in list do
            if vise.joaat(short) == code % 4294967296 then
                return name
            end
        end
    end
    return nil
end

-- Mod texts, in the game's language (LOCALIZATION::GET_CURRENT_LANGUAGE). Unknown language: English.
local WORDS: { [string]: { [string]: string } } = {
    en = { tambour = "Drum magazine", double = "Double drum magazine", courbe = "Long curved magazine", large = "Extended magazine", metal = "metal", poly = "polymer" },
    fr = { tambour = "Tambour", double = "Double tambour", courbe = "Chargeur en U", large = "Chargeur large", metal = "métal", poly = "polymère" },
    de = { tambour = "Trommelmagazin", double = "Doppeltrommelmagazin", courbe = "Langes Kurvenmagazin", large = "Erweitertes Magazin", metal = "Metall", poly = "Polymer" },
    it = { tambour = "Caricatore a tamburo", double = "Doppio tamburo", courbe = "Caricatore curvo lungo", large = "Caricatore maggiorato", metal = "metallo", poly = "polimero" },
    es = { tambour = "Cargador de tambor", double = "Doble tambor", courbe = "Cargador curvo largo", large = "Cargador ampliado", metal = "metal", poly = "polímero" },
    pt = { tambour = "Carregador de tambor", double = "Tambor duplo", courbe = "Carregador curvo longo", large = "Carregador estendido", metal = "metal", poly = "polímero" },
    pl = { tambour = "Magazynek bębnowy", double = "Podwójny bęben", courbe = "Długi magazynek łukowy", large = "Powiększony magazynek", metal = "metal", poly = "polimer" },
    ru = { tambour = "Барабанный магазин", double = "Двойной барабан", courbe = "Длинный изогнутый магазин", large = "Увеличенный магазин", metal = "металл", poly = "полимер" },
    ko = { tambour = "드럼 탄창", double = "더블 드럼 탄창", courbe = "긴 곡선형 탄창", large = "확장 탄창", metal = "금속", poly = "폴리머" },
    zht = { tambour = "彈鼓", double = "雙彈鼓", courbe = "長弧形彈匣", large = "擴充彈匣", metal = "金屬", poly = "聚合物" },
    ja = { tambour = "ドラムマガジン", double = "ダブルドラムマガジン", courbe = "ロングカーブマガジン", large = "拡張マガジン", metal = "メタル", poly = "ポリマー" },
    esmx = { tambour = "Cargador de tambor", double = "Doble tambor", courbe = "Cargador curvo largo", large = "Cargador ampliado", metal = "metal", poly = "polímero" },
    zhs = { tambour = "弹鼓", double = "双弹鼓", courbe = "长弧形弹匣", large = "扩容弹匣", metal = "金属", poly = "聚合物" },
}

local language = "en"
local function name_of(d: any): string
    local w = WORDS[language] or WORDS.en
    return string.format("%s %d (%s)", w[d.kind], d.size, if d.poly then w.poly else w.metal)
end

local ready, started = false, false
local sold: { any } = {} -- items already on sale, to be renamed if the language changes

local function log(text: string)
    vise.log(TAG .. text)
end

local function call(name: string, sig: string, ...: any): any
    local ok, result = pcall(vise.native.call :: any, name, sig, ...)
    if ok then
        return result
    end
    log(name .. " impossible : " .. tostring(result))
    return nil
end

local function words(text: string): buffer
    local b = buffer.create(#text + 1)
    buffer.writestring(b, 0, text)
    return b
end

-- True when the item is on sale, false to try again, nil if it is refused
local function install(d: any): boolean?
    if call("VISE::_ITEM_INFO_ADD", "u64,u64->i32", d.item, d.like) ~= 1 then
        return false
    end
    local named = call("VISE::_ITEM_SET_NAME", "u64,buf->i32", d.item, words(name_of(d)))
    if named == -3 then
        return false
    elseif named ~= 1 then
        return nil
    end
    local sold = call("VISE::_STORE_ITEM_ADD", "u64,u64,u64->i32", d.item, d.price, d.like)
    if type(sold) ~= "number" or sold < 0 then
        return nil
    end
    local listed = call("VISE::_ITEM_SET_ADD_LIKE", "u64,u64->i32", d.item, d.like)
    if listed == -1 then
        return false
    elseif type(listed) ~= "number" or listed < 0 then -- 0: already in the list
        return nil
    end
    -- known to the game before the save is loaded, from the next start
    call("VISE::_ITEM_INFO_PRELOAD", "u64,u64->i32", d.item, d.like)
    return true
end

vise.events.on("ak_tambours", function()
    ready = true
end)

vise.on_tick(function()
    if started then
        return
    end
    started = true
    local left = table.clone(DRUMS)
    for _ = 1, 120 do
        vise.wait(3000)
        local ped = if ready and vise.native.available() then call("PLAYER::PLAYER_PED_ID", "->h") else nil
        if ped ~= nil and vise.native.handle_valid(ped) then
            local code = call("LOCALIZATION::GET_CURRENT_LANGUAGE", "->i32")
            language = lang_of(code) or "en"
            for i = #left, 1, -1 do
                local result = install(left[i])
                if result == true then
                    log(name_of(left[i]) .. " en vente")
                    table.insert(sold, left[i])
                    table.remove(left, i)
                elseif result == nil then
                    log("erreur : " .. name_of(left[i]) .. " refuse")
                    table.remove(left, i)
                end
            end
            if #left == 0 then
                return
            end
        end
    end
    log("erreur : les chargeurs n'ont pas pu etre mis en vente")
end)

-- The game's language can change during play: the names follow. Only the words change, nothing is added to the shop again.
vise.on_tick(function()
    vise.wait(1500)
    if #sold == 0 or not vise.native.available() then
        return
    end
    local now = lang_of(call("LOCALIZATION::GET_CURRENT_LANGUAGE", "->i32")) or "en"
    if now ~= language then
        language = now
        for _, d in sold do
            call("VISE::_ITEM_SET_NAME", "u64,buf->i32", d.item, words(name_of(d)))
        end
        log("langue " .. now .. ", " .. #sold .. " noms")
    end
end)

-- Magazine attached to the carried AK --------------------------------------------------------------
local AK = 0x5DD5E66D
local KIT_SLOT = 0x055BAF0C
local MAG_SLOT = 0xA06E8236
local HANDS_AND_BACK = { 0, 1, 9, 10 }

type Part = { item: number, on: boolean, rec: buffer }

local function children(inv: number, parent: buffer, slot: number): { Part }
    local result: { Part } = {}
    local count = call("INVENTORY::INVENTORY_GET_CHILDREN_IN_SLOT_COUNT", "i32,buf,u32->i32", inv, parent, slot)
    if type(count) ~= "number" then
        return result
    end
    for i = 0, math.min(count, 24) - 1 do
        local rec = buffer.create(128)
        if call("INVENTORY::_INVENTORY_GET_CHILDREN_IN_SLOT_ITEM", "i32,buf,u32,i32,buf->b", inv, parent, slot, i, rec) then
            table.insert(result, { item = buffer.readu32(rec, 0x10), on = buffer.readu8(rec, 0x28) ~= 0, rec = rec })
        end
    end
    return result
end

-- Slots --------------------------------------------------------------------------------------------
-- Each weapon has its own. They are asked from the game once per weapon: first the attached kit, then, in that kit,
-- the slot that holds a magazine of the family.
local FAMILY: { [number]: boolean } = {
    [0xD34CB9CA] = true, [0x8C30AB93] = true, [0x9B29FE0B] = true, [0x5376EE76] = true, [0xD10E1B60] = true, [0x7F9C1EE8] = true,
    [0x87F4712E] = true, [0x9EFE9441] = true, [0xBD187624] = true, [0x8B46F83B] = true, [0x88A72C6C] = true, [0xB07A3E19] = true,
    -- Duke 556
    [0x2B2BF784] = true, [0x4FE8C0F5] = true, [0xE353389D] = true, [0xD5149C20] = true, [0x58E0FEDB] = true, [0x468E5A36] = true,
    [0xB449C107] = true, [0xBA583229] = true, [0xF75464F9] = true, [0xE8E495C3] = true, [0xBE5C4DDE] = true, [0xA2069B7E] = true,
    -- Vom Feuer VF-G1
    [0x57FB9924] = true, [0x6A573DDB] = true, [0x5DB89CB1] = true, [0x1A860E8D] = true, [0x24782271] = true, [0xF08BD2B2] = true, [0x0E1F0E30] = true,
    [0xEADC70CA] = true, [0xF0AD49EF] = true, [0xE2B7007F] = true, [0xAEF0F9F7] = true, [0xA42E7401] = true, [0x8B068C61] = true,
    [0x3AF0DCB8] = true, [0x858771E4] = true, [0x06B773C3] = true, [0x98901776] = true, [0x92526567] = true, [0x841B48F9] = true,
    [0xE426FF44] = true, [0x98168F53] = true, [0xB3EB3AD1] = true, [0xDBE058B6] = true,
    -- AdB FRA
    [0xBEFBA407] = true, [0x856D321E] = true, [0xAB6499DC] = true,
    [0xC7280175] = true, [0xB13A0C7D] = true, [0xAB41837F] = true, [0x94A65C57] = true, [0xE6A8A36D] = true, [0xE4BD4012] = true,
}
type Places = { kit: number, mag: number }
local places: { [number]: Places } = { [AK] = { kit = KIT_SLOT, mag = MAG_SLOT } }
local tries: { [number]: number } = {}

local function slots_of(item: number): { number }
    local result: { number } = {}
    local info = buffer.create(128)
    if call("ITEMDATABASE::ITEMDATABASE_FILLOUT_ITEM_INFO", "u32,buf->b", item, info) ~= true then
        return result
    end
    local kind = buffer.readu32(info, 4)
    local count = call("ITEMDATABASE::_ITEMDATABASE_GET_HAS_SLOT_COUNT", "u32->u32", kind)
    if type(count) ~= "number" then
        return result
    end
    for i = 0, math.min(count, 64) - 1 do
        local out = buffer.create(16)
        if call("ITEMDATABASE::_ITEMDATABASE_GET_HAS_SLOT_INFO", "u32,i32,buf->b", kind, i, out) == true then
            table.insert(result, buffer.readu32(out, 0))
        end
    end
    return result
end

local function find_places(inv: number, weapon: buffer): Places?
    local item = buffer.readu32(weapon, 0x10)
    if item == 0 or places[item] then
        return places[item]
    end
    local seen = (tries[item] or 0) + 1
    tries[item] = seen
    if seen > 3 and seen % 40 ~= 0 then -- a weapon from another family: only ask again once in a while
        return nil
    end
    local first = slots_of(item)
    local inside = 0
    for _, kit_slot in first do
        for _, kit in children(inv, weapon, kit_slot) do
            if kit.on then
                for _, slot in slots_of(kit.item) do
                    inside += 1
                    for _, part in children(inv, kit.rec, slot) do
                        if FAMILY[part.item] then
                            places[item] = { kit = kit_slot, mag = slot }
                            log(string.format("arme %08X : kit %08X, chargeur %08X", item, kit_slot, slot))
                            return places[item]
                        end
                    end
                end
            end
        end
    end
    if seen == 1 then
        log(string.format("arme %08X : %d et %d emplacements, aucun de nos chargeurs", item, #first, inside))
    end
    return nil
end

local function hex(guid: buffer): string
    return string.format("%08X%08X%08X%08X", buffer.readu32(guid, 0), buffer.readu32(guid, 4),
        buffer.readu32(guid, 8), buffer.readu32(guid, 12))
end

-- Capacity of an added magazine, nil if it is not one
local function drum_size(item: number): number?
    for _, d in DRUMS do
        if d.item == item then
            return d.size
        end
    end
    return nil
end

local function is_drum(item: number): boolean
    return drum_size(item) ~= nil
end

local function set_mounted(inv: number, part: Part, on: boolean)
    call("INVENTORY::_INVENTORY_EQUIP_ITEM_WITH_GUID", "i32,buf,b,u32->i32", inv, part.rec, on, 0)
end

local empty: { [string]: number } = {} -- times in a row the weapon was seen without a magazine
local broken: { [string]: number } = {} -- times in a row the drum noted as attached did not count
local said: { [string]: string } = {}
local repairs = 0 -- repairs announced by the plugin
local refreshed: { [string]: number } = {}

vise.events.on("ak_tambours_repare", function()
    repairs += 1
end)

local function check(inv: number, guid: buffer)
    local weapon = buffer.create(128)
    if call("INVENTORY::INVENTORY_GET_INVENTORY_ITEM", "i32,buf,buf,b->b", inv, guid, weapon, false) ~= true then
        return
    end
    local at = find_places(inv, weapon)
    if at == nil then
        return
    end
    local key = hex(guid)
    for _, kit in children(inv, weapon, at.kit) do
        if kit.on then
            local mags = children(inv, kit.rec, at.mag)
            local names, on = "", 0
            local mounted: Part? = nil
            for _, mag in mags do
                names ..= string.format(" %08X%s", mag.item, if mag.on then "*" else "")
                if mag.on then
                    on = mag.item
                    mounted = mag
                end
            end
            if said[key] ~= names then
                said[key] = names
                log(string.format("%08X chargeurs :", buffer.readu32(weapon, 0x10)) .. names)
            end
            if on ~= 0 then
                empty[key] = 0
                local kept = vise.storage.get("tambour_" .. key)
                if is_drum(on) and kept ~= on then
                    vise.storage.set("tambour_" .. key, on)
                elseif not is_drum(on) and kept ~= nil then
                    vise.storage.remove("tambour_" .. key)
                end
                local size = if is_drum(on) then call("WEAPON::_GET_MAX_AMMO_IN_CLIP_BY_GUID", "i32,buf->i32", inv, guid) else nil
                local wanted = drum_size(on)
                if mounted and size == wanted and size ~= nil and (refreshed[key] or 0) ~= repairs then
                    refreshed[key] = repairs
                    set_mounted(inv, mounted, false)
                    vise.wait(100)
                    set_mounted(inv, mounted, true)
                    log(string.format("%08X remis sur l'arme", on))
                end
                if size == nil or size == wanted then
                    broken[key] = 0
                    return
                end
                local seen = (broken[key] or 0) + 1
                broken[key] = seen
                if mounted and seen >= 2 and seen <= 6 then
                    set_mounted(inv, mounted, false)
                    vise.wait(100)
                    set_mounted(inv, mounted, true)
                    vise.wait(300)
                    log(string.format("%08X raccroche, capacite %s puis %s", on, tostring(size),
                        tostring(call("WEAPON::_GET_MAX_AMMO_IN_CLIP_BY_GUID", "i32,buf->i32", inv, guid))))
                end
                return
            end
            -- no magazine attached: twice in a row, then put it back (five tries at most)
            local times = (empty[key] or 0) + 1
            empty[key] = times
            if times < 2 or times > 6 then
                return
            end
            local kept = vise.storage.get("tambour_" .. key)
            local target: Part? = nil
            for _, mag in mags do
                if mag.item == kept or (is_drum(mag.item) and (target == nil or target.item ~= kept)) then
                    target = mag
                end
            end
            target = target or mags[1]
            if target then
                set_mounted(inv, target, true)
                log(string.format("%08X remonte", target.item))
            end
            return
        end
    end
end

vise.on_tick(function()
    vise.wait(700)
    if not ready or not vise.native.available() then
        return
    end
    local ped = call("PLAYER::PLAYER_PED_ID", "->h")
    if ped == nil or not vise.native.handle_valid(ped) then
        return
    end
    local inv = call("INVENTORY::_INVENTORY_GET_INVENTORY_ID_FROM_PED", "h->i32", ped)
    if type(inv) ~= "number" then
        return
    end
    local done: { [string]: boolean } = {}
    for _, point in HANDS_AND_BACK do
        local guid = buffer.create(16)
        call("WEAPON::GET_PED_WEAPON_GUID_AT_ATTACH_POINT", "h,buf,i32,b->b", ped, guid, point, false)
        local key = hex(guid)
        if not done[key] then
            done[key] = true
            check(inv, guid)
        end
    end
end)

-- Reloading and carrying the weapon ----------------------------------------------------------------
-- Change a number, then save this file: applied without restarting the game (then holster or draw the weapon).
-- 0 everywhere: like the game. For the back, the other numbers are the positions built into the magazine models.
local OPTIONS: { [string]: number } = {
    gestes = 1, -- reload animations made for the added magazines
    dosU = 0, -- U-shaped magazine on the back: 0 (the game's position, chosen by S1N4Y), 1 or 2 (further from the body)
    dos150 = 2, -- double drum on the back: 1 (further), 2 (position chosen by S1N4Y), 3 (even further)
    dukedos150 = 2, -- same for the Duke 556 (position chosen by S1N4Y)
    duke75 = 0, -- Duke 556, front hand with the 75 drum: 0 (the game's position), then 1 to 4 as below
    duke150 = 1, -- Duke 556, front hand with the double drum: 1 (3 cm further, kept by S1N4Y)
    vfgdos150 = 2, -- VF-G1, double drum on the back: 1, 2 or 3 as above (kept by S1N4Y)
    vfg75 = 0, -- VF-G1, front hand with the 75 drum: the game's position
    frados100 = 2, -- AdB FRA, double drum on the back: 1, 2 or 3 as above (chosen by S1N4Y)
    fra60 = 0, -- AdB FRA, front hand with the 60 drum: the game's position
}
-- Positions chosen in game for each character. 0: the game's position.
-- dos75: 75 drum on the back, 1 (in between), 2 (a little closer to the body), 3 (a little further)
-- dukedos75, vfgdos75, heados75: same for the Duke 556, the VF-G1 and the Heathen (chosen by S1N4Y)
-- frados60: AdB FRA, 60 drum on the back: 1 (closest), 2 (1.5 cm further), 3 (3.5 cm further); kept by S1N4Y
-- vfg150: VF-G1, front hand with the double drum, Jason 3 cm further, Lucia 6 cm
-- fra100: AdB FRA, front hand with the double drum, 7.5 cm further for both; chosen by S1N4Y
-- With a foregrip, the plugin leaves the hand where the game puts it, whatever the setting.
-- hind75, hind150: Kozlov Hind, front hand further by 1 (5.5 cm), 2 (7.5 cm), 3 (9 cm), 4 (10.5 cm)
local JASON, LUCIA = 0x072B3FF4, 0xD058819F
local BY_CHARACTER: { [number]: { [string]: number } } = {
    [JASON] = { dos75 = 1, dukedos75 = 2, vfgdos75 = 2, heados75 = 1, frados60 = 1, fra100 = 4, vfg150 = 1, hind75 = 0, hind150 = 2 },
    [LUCIA] = { dos75 = 0, dukedos75 = 0, vfgdos75 = 0, heados75 = 0, frados60 = 2, fra100 = 4, vfg150 = 3, hind75 = 0, hind150 = 3 },
}
-- Double drum, front hand further by: 1 (3 cm), 2 (4.5 cm), 3 (6 cm), 4 (7.5 cm). Positions chosen by S1N4Y.
local FRONT_WITH_STOCK = 1
local FRONT_WITHOUT_STOCK = 2
local STOCK_SLOT = 0x86E3A25B
local NO_STOCK: { [number]: boolean } = { [0x3A32A110] = true, [0xFE9AB337] = true }

-- A real stock is attached
local function has_stock(inv: number, kit: buffer): boolean
    for _, part in children(inv, kit, STOCK_SLOT) do
        if part.on then
            return not NO_STOCK[part.item]
        end
    end
    return false
end

-- Code of the magazine on the weapon in hand, 0 if it is not the AK, the Hind, the Duke, the VF-G1, the Heathen or the FRA, or if it is holstered;
-- then whether it has a stock, and which weapon it is
local function held(ped: any, inv: number): (number, boolean, number)
    for point = 0, 1 do
        local guid, weapon = buffer.create(16), buffer.create(128)
        call("WEAPON::GET_PED_WEAPON_GUID_AT_ATTACH_POINT", "h,buf,i32,b->b", ped, guid, point, false)
        local at = if call("INVENTORY::INVENTORY_GET_INVENTORY_ITEM", "i32,buf,buf,b->b", inv, guid, weapon, false) == true
            then find_places(inv, weapon) else nil
        if at then
            for _, kit in children(inv, weapon, at.kit) do
                if kit.on then
                    for _, mag in children(inv, kit.rec, at.mag) do
                        if mag.on then
                            return mag.item, has_stock(inv, kit.rec), buffer.readu32(weapon, 0x10)
                        end
                    end
                end
            end
        end
    end
    return 0, false, 0
end

local told = false
local who_told = 0 -- only sent again when the character changes
local last, missing = 0, 0
local front_told = -1 -- only sent again when the stock changes: the F3 tool may pick another position in the meantime

vise.on_tick(function()
    vise.wait(250)
    if not ready or not vise.native.available() then
        return
    end
    if not told then
        told = true
        for name, value in OPTIONS do
            vise.events.emit("ak_tambours_option", string.format("%s=%d", name, value))
        end
    end
    local ped = call("PLAYER::PLAYER_PED_ID", "->h")
    if ped == nil or not vise.native.handle_valid(ped) then
        return
    end
    local who = call("PLAYER::_GET_PLAYER_CHARACTER_HASH", "i32->u32", 0)
    if type(who) == "number" and who ~= who_told and BY_CHARACTER[who] then
        who_told = who
        for name, value in BY_CHARACTER[who] do
            vise.events.emit("ak_tambours_option", string.format("%s=%d", name, value))
        end
        log("places de " .. (if who == LUCIA then "Lucia" else "Jason"))
    end
    local inv = call("INVENTORY::_INVENTORY_GET_INVENTORY_ID_FROM_PED", "h->i32", ped)
    if type(inv) ~= "number" then
        return
    end
    local item, stock, weapon = held(ped, inv)
    if item ~= 0 then
        last, missing = item, 0
        local front = if stock then FRONT_WITH_STOCK else FRONT_WITHOUT_STOCK
        if weapon == AK and front ~= front_told then
            front_told = front
            vise.events.emit("ak_tambours_option", string.format("avant150=%d", front))
        end
    else -- two empty reads in a row before believing it
        missing += 1
        if missing >= 2 then
            last = 0
        end
    end
    vise.events.emit("ak_tambours_main", string.format("%08X", last))
end)
