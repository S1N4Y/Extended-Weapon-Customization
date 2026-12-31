-- Adds the AK's 6th stock, "None", to the shop menu, using the game's official empty stock
-- (weaponmod_autorifle_assault_stock_null). Needs the ak_bouchon.asi plugin.
-- Nothing is written to the game files.
-- To remove it: close the game, then delete this file and ak_bouchon.asi.

local TAG = "[AKSANS] "
local MODEL = 0xA6845D23 -- standard Wood stock: used as a template (no bonus)
local AFTER = 0xDA2FC475 -- Modern stock: the last one in the list, "None" comes right after
local ITEM = 0x3A32A110 -- the AK's official empty stock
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
local NAMES: { [string]: string } = {
    en = "None",
    fr = "Sans",
    de = "Ohne",
    it = "Nessuno",
    es = "Ninguna",
    pt = "Nenhuma",
    pl = "Brak",
    ru = "Нет",
    ko = "없음",
    zht = "無",
    ja = "なし",
    esmx = "Ninguna",
    zhs = "无",
}
local PRICE = 10

local function log(text: string)
    vise.log(TAG .. text)
end

local function call(name: string, sig: string, ...: any): any
    local ok, result = pcall(vise.native.call, name :: any, sig, ...)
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

local language = "en"

-- True when everything is in place, false to try again, nil if refused
local function install(): boolean?
    local added = call("VISE::_ITEM_INFO_ADD", "u64,u64->i32", ITEM, MODEL)
    if added ~= 1 then
        return false
    end
    language = lang_of(call("LOCALIZATION::GET_CURRENT_LANGUAGE", "->i32")) or "en"
    local named = call("VISE::_ITEM_SET_NAME", "u64,buf->i32", ITEM, words(NAMES[language]))
    if named == -3 then
        return false -- ak_bouchon.asi has not handed the part over to VISE yet
    end
    if named ~= 1 then
        return nil
    end
    local sold = call("VISE::_STORE_ITEM_ADD", "u64,u64,u64->i32", ITEM, PRICE, MODEL)
    if type(sold) ~= "number" or sold < 0 then
        return nil
    end
    local listed = call("VISE::_ITEM_SET_ADD_LIKE", "u64,u64->i32", ITEM, AFTER)
    if listed == -1 then
        return false
    end
    if type(listed) ~= "number" or listed < 1 then
        return nil
    end
    return true
end

local started, sold = false, false
vise.on_tick(function()
    if started then
        return
    end
    started = true
    for _ = 1, 60 do
        vise.wait(5000)
        local ped = if vise.native.available() then call("PLAYER::PLAYER_PED_ID", "->h") else nil
        if ped ~= nil and vise.native.handle_valid(ped) then
            local result = install()
            if result == true then
                sold = true
                return
            elseif result == nil then
                log("erreur : la crosse Sans est refusee, rien n'est ajoute au menu")
                return
            end
        end
    end
    log("erreur : la crosse Sans n'a pas pu etre ajoutee")
end)

-- The game's language can change during play: the name follows
vise.on_tick(function()
    vise.wait(1500)
    if not sold or not vise.native.available() then
        return
    end
    local now = lang_of(call("LOCALIZATION::GET_CURRENT_LANGUAGE", "->i32")) or "en"
    if now ~= language then
        language = now
        call("VISE::_ITEM_SET_NAME", "u64,buf->i32", ITEM, words(NAMES[now]))
    end
end)
