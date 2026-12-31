-- AK: the stock in the weapon wheel (needs ak_crosse.luau and the ak_natif.asi plugin)
-- On the AK: hold X (cross) = Customize, then hold X = remove / put back the stock, circle = back.
-- Buttons and icons are the game's own. To remove it: delete this file.

local TAG = "[AKROUE2] "
local SCREENS_RVA, SCREEN = 0x0999ABD8, 0x2C790E9C
local BINDINGS_RVA, MODEL, HEAP_RVA = 0x09E24948, 0xAAE9639C, 0x0ABC3C30
local MODEL_SIZE = 0x1C0
local AT_NAME, AT_CUSTOM = 0x6C, 0x183
local AK_NAME = 0x7690A28F
local HOLD_X = 0.9 -- like the game
local AT_PROMPT, AT_PANEL = 0x139, 0x168
local STOCK_LO, SILENCER_LO = 0xB739DEFE, 0xCE49161D

-- Errors only, in vise.log
local logged = 0
local function log(text: string)
    logged += 1
    if logged <= 20 then
        vise.log(TAG .. text)
    end
end

-- vise.memory.read takes about 9 ms per call in this game. The ak_lecture.asi plugin reads the same bytes right away.
local quick = nil :: boolean?
local quiet = 0
local answer = nil :: string?
vise.events.on("ak_lecture_reponse", function(text: any)
    answer = if type(text) == "string" then text else ""
end)

-- The plugin answers in hexadecimal, 8 digits per 4-byte word
local function bytes_of(text: string, size: number): buffer
    local b = buffer.create(size)
    for i = 0, size - 4, 4 do
        buffer.writeu32(b, i, tonumber(string.sub(text, i * 2 + 1, i * 2 + 8), 16) or 0)
    end
    return b
end

local function mem(address: number, size: number): buffer?
    if address < 0x10000 or address > 0x7FFFFFFFFFFF then
        return nil
    end
    if quick ~= false and size <= 512 and size % 4 == 0 then
        answer = nil
        vise.events.emit("ak_lecture", string.format("%X,%X", address, size))
        local text = answer :: string?
        if text ~= nil then
            quick = true
            return if #text == size * 2 then bytes_of(text, size) else nil
        end
        quiet += 1
        if quick or quiet >= 5 then -- plugin missing or silent: VISE's own reads, as before
            quick = false
            log("ak_lecture.asi ne repond pas, lecture lente")
        end
    end
    return vise.memory.read(address, size)
end

local function ptr(b: buffer, at: number): number
    return buffer.readu32(b, at) + buffer.readu32(b, at + 4) * 4294967296
end

local function find_screen(base: number): number?
    local slot = mem(base + SCREENS_RVA, 8)
    local head = if slot then mem(ptr(slot, 0) + 0x20, 0x10) else nil
    local n = if head then buffer.readu16(head, 8) else 0
    local rows = if head and n > 0 and n <= 256 then mem(ptr(head, 0), n * 16) else nil
    if rows then
        for i = 0, n - 1 do
            if buffer.readu32(rows, i * 16) == SCREEN then
                return ptr(rows, i * 16 + 8)
            end
        end
    end
    return nil
end

local function is_open(screen: number): boolean
    local b = mem(screen, 0x40)
    if b == nil then
        return false
    end
    local vis = buffer.readu32(b, 0x34)
    return buffer.readu8(b, 0x3A) == 2 and buffer.readu16(b, 0x38) == 0
        and (bit32.band(vis, 2) ~= 0 or bit32.band(vis, 1) == 0)
end

local function mul(a: number, b: number): number
    local lo, hi = a % 65536, a // 65536
    return (lo * b + (hi * b % 65536) * 65536) % 4294967296
end

local function binding_of(base: number): number?
    local head = mem(base + BINDINGS_RVA, 0x10)
    if head == nil then
        return nil
    end
    local groups, storage = buffer.readu32(head, 0), ptr(head, 8)
    if groups == 0 or groups > 4096 or bit32.band(groups, groups - 1) ~= 0 then
        return nil
    end
    local h = MODEL
    h = mul(bit32.bxor(h, bit32.rshift(h, 16)), 0x85EBCA6B)
    h = mul(bit32.bxor(h, bit32.rshift(h, 13)), 0xC2B2AE35)
    h = bit32.bxor(h, bit32.rshift(h, 16))
    for probe = 0, math.min(groups, 8) - 1 do
        local g = mem(storage + bit32.band(bit32.rshift(h, 7) + probe, groups - 1) * 0x190, 0x190)
        if g == nil then
            return nil
        end
        local empty = false
        for slot = 0, 15 do
            local control = buffer.readu8(g, slot)
            empty = empty or control == 0x80
            if control == bit32.band(h, 0x7F) and buffer.readu32(g, 0x10 + slot * 0x18) == MODEL then
                return ptr(g, 0x18 + slot * 0x18)
            end
        end
        if empty then
            return nil
        end
    end
    return nil
end

-- The wheel's data: a script reference, converted the way the game does it
local function find_model(base: number): number?
    local binding = binding_of(base)
    local b = if binding then mem(binding + 0x4C0, 0x10) else nil
    local heap = mem(base + HEAP_RVA, 8)
    if b == nil or heap == nil then
        return nil
    end
    local handle, class = buffer.readu32(b, 0), buffer.readu32(b, 8)
    local t = mem(ptr(heap, 0) + bit32.band(handle, 0xF) * 64 + 0x1590, 0x10)
    local size = if t then buffer.readu32(t, 0xC) else 0
    if t == nil or size < 8 or size > 256 then
        return nil
    end
    local row = mem(ptr(t, 0) + bit32.extract(handle, 4, 16) * size, 8)
    local at = if row then buffer.readu32(row, 0) + buffer.readu32(row, 4) % 16777216 * 4294967296 else 0
    local o = mem(at, 8)
    local k = if o then mem(ptr(o, 0), 0x20) else nil
    return if k and buffer.readu32(k, 0x18) == class then at else nil
end

local function ask(name: string): any
    local ok, r = pcall(vise.exports.call, "ak_crosse." .. name)
    if not ok then
        log(name .. " : " .. tostring(r))
        return nil
    end
    return r
end

-- Tracking the wheel -------------------------------------------------------------
local base, screen = 0, nil :: number?
local open, model = false, nil :: number?
local info: { [string]: any } = { found = false }
local info_age, retry = 0, 0
local x_time, x_ready = 0, false
local slots_at, slots_age, slots_ok = 0, 9, false
local stock_state, has_silencer = nil :: number?, false
local forced = false                  -- "Customize" lit by us
local prompt_late, icon_late = 0, 0   -- how long the game has not been following
local game_menu = false
local icon_sent = nil :: number?                   -- last icon state handed to the plugin, which holds it
local pending = 0

local function reset()
    x_time, x_ready = 0, false
end

local function refresh()
    info = ask("status") or { found = false }
    info_age = 0
end

-- The plugin keeps the button lit and the icon dark, even when the game redraws the wheel
local prompt_sent = nil :: boolean?
local function want(text: string)
    vise.events.emit("ak_natif", text)
    if text == "m139=1" or text == "p=1" then
        prompt_sent = true
    elseif text == "m139=0" or text == "p=0" then
        prompt_sent = false
    end
end

local function can_change(): boolean
    return info.found == true and info.owned and not info.locked and (info.stock or info.can_refit)
end

local function icon_state(): number
    -- AK unknown to ak_crosse (variant, several AKs): the game's icon, and no button of ours
    return if info.stock or info.found ~= true then 2 elseif info.locked then 0 else 1
end

-- The game's MODS row: 8 slots { type, state (0 empty, 1 removed, 2 attached), image key }
local function read_slots(m: buffer, dt: number)
    slots_age += dt
    if slots_age < 0.08 then
        return
    end
    slots_age = 0
    if slots_at == 0 then
        local panel = mem(ptr(m, AT_PANEL) + 0xA0, 8)
        slots_at = if panel then ptr(panel, 0) else 0
        return
    end
    local b = mem(slots_at, 0x100)
    slots_ok = b ~= nil
    stock_state, has_silencer = nil, false
    if b then
        for i = 0, 0xE0, 0x20 do
            local key, state = buffer.readu32(b, i + 0x10), buffer.readu32(b, i + 8)
            if key == STOCK_LO then
                stock_state = state
            elseif key == SILENCER_LO and state > 0 then
                has_silencer = true
            end
        end
    end
end

-- In the AK menu, the game shows its own "Customize" button again (cross to hold, ring,
-- click) with the words for the stock. Square stays free for the suppressor.
-- The game's text is put back before the normal button shows again.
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
local STOCK_WORDS: { [string]: { [string]: string } } = {
    en = { off = "Remove stock", on = "Attach stock" },
    fr = { off = "Retirer la crosse", on = "Remettre la crosse" },
    de = { off = "Schaft abnehmen", on = "Schaft anbringen" },
    it = { off = "Rimuovi calcio", on = "Monta calcio" },
    es = { off = "Quitar culata", on = "Montar culata" },
    pt = { off = "Remover coronha", on = "Colocar coronha" },
    pl = { off = "Zdejmij kolbę", on = "Załóż kolbę" },
    ru = { off = "Снять приклад", on = "Поставить приклад" },
    ko = { off = "개머리판 제거", on = "개머리판 장착" },
    zht = { off = "拆下槍托", on = "裝上槍托" },
    ja = { off = "ストックを外す", on = "ストックを付ける" },
    esmx = { off = "Quitar culata", on = "Colocar culata" },
    zhs = { off = "拆下枪托", on = "装上枪托" },
}
local language = "en"

local BUTTON_LABEL = 0x1D1DCCD9
local button_words, label_ok = "", nil :: boolean?

local function native(name: string, sig: string, ...: any): any
    local ok, r = pcall(vise.native.call :: any, name, sig, ...)
    if not ok then
        log(name .. " : " .. tostring(r))
        return nil
    end
    return r
end

local function set_words(words: string)
    if words == button_words then
        return
    end
    button_words = words
    if words == "" then
        native("VISE::_CLEAR_TEXT_LABEL", "u32->b", BUTTON_LABEL)
    else
        local b = buffer.create(#words + 1)
        buffer.writestring(b, 0, words)
        native("VISE::_SET_TEXT_LABEL", "u32,buf->b", BUTTON_LABEL, b)
    end
end

-- Does the game really have a text at this place? If not, leave it alone. It changes with the language: it is not compared.
local function check_label(): boolean
    if label_ok == nil then
        local out = buffer.create(128)
        local n = native("VISE::_GET_TEXT_LABEL", "u32,buf,i32->i32", BUTTON_LABEL, out, 128)
        local words = if type(n) == "number" and n > 0 then buffer.readstring(out, 0, n) else ""
        label_ok = words ~= ""
        if not label_ok then
            log("pas de texte pour le bouton, laisse tel quel")
        end
    end
    return label_ok == true
end

local function step(dt: number)
    info_age += dt
    if pending > 0 then
        pending -= dt
        if pending <= 0 then
            refresh()
        end
    elseif info_age > 0.5 then
        refresh()
    end
    retry -= dt
    if model == nil and retry <= 0 then
        retry = 0.25
        model = find_model(base)
    end
    local m = if model then mem(model :: number, MODEL_SIZE) else nil
    if m == nil then
        reset()
        return
    end
    local name = buffer.readu32(m, AT_NAME)
    local selected = name == AK_NAME
    read_slots(m, dt)
    local lit = buffer.readu8(m, AT_PROMPT) == 1
    if not selected then
        if button_words ~= "" then
            set_words("")
        end
        game_menu, prompt_late, icon_late = false, 0, 0
        if forced and slots_age == 0 and slots_ok then
            if lit and not has_silencer then
                want("m139=0")
            end
            forced = false
        end
        reset()
        return
    end
    -- MODS row: dark if the stock is put away, blank if "None" comes from the shop
    local state = icon_state()
    if pending <= 0 and (stock_state ~= state or icon_sent ~= state) then
        if slots_age == 0 and stock_state and icon_late < 3 then
            want("s=" .. state)
            icon_sent = state
        end
        icon_late += dt
    else
        icon_late = 0
    end
    local usable = can_change()
    -- Has the game opened its own "Customize" menu?
    local inside = buffer.readu8(m, AT_CUSTOM) == 0
    if inside ~= game_menu then
        game_menu = inside
        reset()
    end
    local words = ""
    if game_menu and usable and check_label() then
        local w = STOCK_WORDS[language] or STOCK_WORDS.en
        words = if info.stock then w.off else w.on
        if pending > 0 then
            words = button_words -- the stock is changing: wait for the result
        end
    end
    local ask_prompt = usable and (not game_menu or (words ~= "" and pending <= 0))
    if words ~= button_words then
        ask_prompt = false -- turn off, change the words, then turn back on
        if not lit or not usable then
            set_words(words)
        end
    end
    if not usable and (not lit or has_silencer or not slots_ok) then
        -- nothing of ours on this AK; when lit with a suppressor, it is the game's normal button
        forced = forced and not slots_ok
        if prompt_sent then
            want("p=0")
        end
        prompt_late = 0
    elseif lit ~= ask_prompt and (lit == false or forced) then
        if prompt_late < 3 then
            want(if ask_prompt then "m139=1" else "m139=0")
        end
        forced = true
        prompt_late += dt
    else
        prompt_late = 0
    end
    -- Outside the menu, the game handles "Customize". Inside, holding cross changes the stock.
    if not usable or not game_menu then
        reset()
        return
    end
    local x_down = vise.input.pad_is_down("A" :: any)
    x_ready = x_ready or not x_down -- the button must be released between two actions
    -- the game turns its own button off just before the hold ends: that short moment is allowed
    x_time = if x_down and x_ready and prompt_late < 0.4 and button_words ~= "" and pending <= 0 then x_time + dt else 0
    if x_time >= HOLD_X then
        ask("toggle")
        x_time, x_ready, pending = 0, false, 0.4
    end
end

-- Wheel closed: the plugin knows in advance what to show, so nothing flickers on opening
local function prepare(dt: number)
    if button_words ~= "" then
        set_words("")
    end
    info_age += dt
    if info_age < 1 then
        return
    end
    refresh()
    local usable, state = can_change(), icon_state()
    if prompt_sent ~= usable then
        want(if usable then "p=1" else "p=0")
    end
    if usable then
        forced = true
    end
    if icon_sent ~= state then
        want("i=" .. state)
        icon_sent = state
    end
end

local frame = 0
vise.on_tick(function(dt: number)
    if not vise.native.available() then
        return
    end
    if base == 0 then
        local ok, text = pcall(vise.native.call, "VISE::_GAME_IMAGE_BASE" :: any, "->u64")
        base = if ok then tonumber(tostring(text)) or 0 else 0
        return
    end
    if screen == nil then
        screen = find_screen(base)
        if screen == nil then
            vise.wait(2000)
            return
        end
        native("VISE::_CLEAR_TEXT_LABEL", "u32->b", BUTTON_LABEL)
    end
    frame += 1
    local now = if open and frame % 3 ~= 0 then true else is_open(screen :: number)
    if now ~= open then
        open = now
        reset()
        model, retry, pending = nil, 0, 0
        slots_at, slots_age, slots_ok, stock_state, game_menu, prompt_late, icon_late = 0, 9, false, nil, false, 0, 0
        if open then
            local code = native("LOCALIZATION::GET_CURRENT_LANGUAGE", "->i32")
            local now_language = lang_of(code) or "en"
            if now_language ~= language then
                language = now_language
                vise.log(TAG .. "langue " .. language .. ", bouton : " .. STOCK_WORDS[language].off)
            end
            refresh()
        else
            prompt_sent, info_age = nil, 1 -- to be prepared right away for the next opening
        end
    end
    if open then
        step(dt)
    else
        prepare(dt)
    end
end)

-- Script reloaded or removed: the game's text is put back
if type(vise.on_unload) == "function" then
    vise.on_unload(function(reason: string)
        if reason ~= "shutdown" and vise.native.available() then
            set_words("")
            want("p=0")
            want("i=2")
        end
    end)
end
