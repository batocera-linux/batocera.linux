-- license:BSD-3-Clause
-- copyright-holders:Jean-Baptiste Leonesio

-- Limits the coins inserted in each coin slot during a game session. The limit
-- is set in the Plugin Options menu, and kept in <homepath>/coinlimit/plugin.cfg
-- ({ "limit": 2 }, 0 turns the limit off), which a frontend can also write.

local exports = {
	name = 'coinlimit',
	version = '1',
	description = 'Coin limit per player',
	license = 'BSD-3-Clause',
	author = { name = 'Jean-Baptiste Leonesio' } }

local coinlimit = exports

local MAX_WAIT = 30        -- seconds before coins are accepted anyway
local BLIND_WAIT = 10      -- seconds to wait when the coin port reads can't be seen
local PULSE_FRAMES = 7     -- length of an inserted coin, plus one frame released
local GAP_FRAMES = 10      -- between two coins, or games take them for one
local REFRESH_FRAMES = 60  -- between two looks at the coin inputs' settings
-- more reads per frame is a busy-wait loop, such as the Neo-Geo BIOS waiting
-- for its sound CPU at boot, not the game polling its coins
local BUSY_READS = 64
local AXIS_THRESHOLD = 32768
local MAX_LIMIT = 100

function coinlimit.startplugin()
	local coins = {}       -- COIN1... -> coin slot state
	local counts = {}      -- COIN1... -> coins inserted in the game session
	local coin_items = {}  -- joystick index -> items used by coin inputs
	local coin_keys = {}   -- keyboard items used by coin inputs
	local blocked = {}     -- inputs kept from the game while a coin button is held
	local session = nil    -- system of the game session
	local session_limit = 0 -- its limit, kept over hard resets
	local limit = 0        -- limit applied, 0 when the plugin is off
	local setting = nil    -- limit of plugin.cfg, used by the next game session
	local problem = nil    -- why the limit is not applied
	local coin_impulse = 0 -- -coin_impulse option
	local started = false
	local blind = false    -- no read tap
	local waiting = false  -- board self test not over yet
	local wait_start = 0
	local reads = 0        -- coin port reads in the current frame
	local frame = 0
	local polled_at = nil  -- last frame with a few coin port reads
	local taps = {}
	-- kept referenced, or the garbage collector removes the notifiers
	local subs = {}
	coinlimit.subscriptions = subs

	local function log(msg) emu.print_verbose('CoinLimit: ' .. msg) end

	local function now() return manager.machine.time:as_double() end

	local function data_path()
		return manager.machine.options.entries.homepath:value():match('[^;]+') .. '/coinlimit'
	end

	local function read_setting()
		local f = io.open(data_path() .. '/plugin.cfg', 'r')
		if not f then return 0 end
		local ok, settings = pcall(require('json').parse, f:read('a'))
		f:close()
		local n = ok and type(settings) == 'table' and tonumber(settings.limit)
		if not n then
			emu.print_error('CoinLimit: cannot read the limit in ' .. data_path() .. '/plugin.cfg')
			return 0
		end
		return math.max(0, math.min(MAX_LIMIT, math.floor(n)))
	end

	local function save_setting()
		local path = data_path()
		if not lfs.attributes(path) then lfs.mkdir(path) end
		local f = io.open(path .. '/plugin.cfg', 'w')
		if not f then
			emu.print_error('CoinLimit: cannot write ' .. path .. '/plugin.cfg')
			return
		end
		f:write(require('json').stringify({ limit = setting }, { indent = true }))
		f:close()
	end

	local function coin_token(field)
		local tok = manager.machine.ioport:input_type_to_token(field.type)
		return tok and tok:match('^COIN%d+$')
	end

	-- the fields of a coin slot in use now: a driver may define several for a
	-- slot, one of them enabled by a DIP switch or a configuration setting
	local function live_fields(tok, c)
		local list = {}
		for _, p in ipairs(c.places) do
			local f = p.port:field(p.mask)
			if f and coin_token(f) == tok then table.insert(list, f) end
		end
		return list
	end

	-- physical coin inputs ignored (needs MAME to expose the lockout to Lua)
	local function set_lockout(on)
		for tok, c in pairs(coins) do
			for _, f in ipairs(c.fields) do f.live.lockout = on end
			for _, f in ipairs(live_fields(tok, c)) do f.live.lockout = on end
		end
	end

	local function unblock_inputs()
		for _, b in ipairs(blocked) do b.field.live.lockout = false end
		blocked = {}
	end

	local function remove_taps()
		for _, t in ipairs(taps) do t:remove() end
		taps = {}
	end

	-- limit off, coin inputs back to MAME, and said on screen: a limit that is
	-- silently not applied is the worst failure
	local function disable(why, detail)
		problem = why
		limit = 0
		pcall(set_lockout, false)
		pcall(unblock_inputs)
		pcall(remove_taps)
		emu.print_error('CoinLimit: ' .. why .. (detail and (': ' .. tostring(detail)) or ''))
		manager.machine:popmessage('Coin limit unavailable: ' .. why)
	end

	-- "JOYCODE_1_SELECT OR KEYCODE_5" -> the code of Select on joystick 0.
	-- A coin key of the keyboard makes no combination: the keys are shared by
	-- the players, and holding one must not keep another player's coin out.
	local function joystick_codes(tokens)
		local input, codes = manager.machine.input, {}
		for idx, item in tokens:gmatch('JOYCODE_(%d+)_([%w_]+)') do
			local dev = tonumber(idx) - 1
			table.insert(codes, { dev = dev, code = input:code_from_token('JOYCODE_' .. idx .. '_' .. item) })
			coin_items[dev] = coin_items[dev] or {}
			table.insert(coin_items[dev], item)
		end
		for item in tokens:gmatch('KEYCODE_([%w_]+)') do
			-- "KEYCODE_2_5" when several keyboards are told apart
			coin_keys[item:match('^%d+_(.+)$') or item] = true
			coin_keys[item] = true
		end
		return codes
	end

	-- the sequences of the coin inputs, which can be changed during the game
	local function read_inputs()
		local input = manager.machine.input
		coin_items, coin_keys = {}, {}
		for tok, c in pairs(coins) do
			local field = live_fields(tok, c)[1] or c.fields[1]
			c.seq = field:input_seq('standard')
			c.codes = joystick_codes(input:seq_to_tokens(c.seq))
		end
	end

	-- "XAXIS" is used by a coin mapped to "XAXIS_LEFT_SWITCH"
	local function is_coin_item(dev, token)
		for _, item in ipairs(coin_items[dev] or {}) do
			if item == token or item:sub(1, #token + 1) == token .. '_' then return true end
		end
		return false
	end

	local function is_direction(token)
		return token:find('AXIS') or token:find('HAT') or token:find('DPAD')
			or token:find('UP$') or token:find('DOWN$') or token:find('LEFT$') or token:find('RIGHT$')
	end

	-- The game's other inputs of a joystick whose coin button goes down are
	-- kept from the game until both are up: the second button of a hotkey
	-- combination is not for the game. Inputs already held go on.
	local function block_inputs(c, devs)
		local input = manager.machine.input
		for _, port in pairs(manager.machine.ioport.ports) do
			for _, field in pairs(port.fields) do
				if not field.is_analog and not coin_token(field) and not field.live.lockout then
					local seq = field:input_seq('standard')
					local used = false
					for idx in input:seq_to_tokens(seq):gmatch('JOYCODE_(%d+)_') do
						used = used or devs[tonumber(idx) - 1]
					end
					if used and not input:seq_pressed(seq) then
						field.live.lockout = true
						table.insert(blocked, { field = field, seq = seq, coin = c })
					end
				end
			end
		end
	end

	-- given back once the coin button and the input itself are up
	local function release_inputs()
		local input = manager.machine.input
		for i = #blocked, 1, -1 do
			local b = blocked[i]
			if not b.coin.held and not input:seq_pressed(b.seq) then
				b.field.live.lockout = false
				table.remove(blocked, i)
			end
		end
	end

	-- the other items of the joysticks whose coin button goes down, and the
	-- keys not held yet: frontends turn gamepad hotkeys into key presses
	-- (Batocera does), and may hide the gamepad from MAME meanwhile. Read with
	-- code_value, item.current is only updated for the inputs in use.
	local function snapshot(c)
		local watch, seen = {}, {}
		local input = manager.machine.input
		for _, own in ipairs(c.codes) do
			if not seen[own.dev] and input:code_value(own.code) ~= 0 then
				seen[own.dev] = true
				for _, dev in pairs(input.device_classes.joystick.devices) do
					if dev.devindex == own.dev then
						for _, item in pairs(dev.items) do
							local t = item.token
							if not is_coin_item(own.dev, t) then
								table.insert(watch, { code = item.code, token = t, base = input:code_value(item.code),
									threshold = is_direction(t) and (t:find('AXIS') and AXIS_THRESHOLD or 0) or nil })
							end
						end
					end
				end
			end
		end
		if next(seen) then
			block_inputs(c, seen)
			for _, dev in pairs(input.device_classes.keyboard.devices) do
				for _, item in pairs(dev.items) do
					if not coin_keys[item.token] and input:code_value(item.code) == 0 then
						table.insert(watch, { code = item.code, token = item.token })
					end
				end
			end
		end
		return watch
	end

	-- any button, or a direction that moves: holding the stick still gives the coin
	local function other_input_used(c)
		local input = manager.machine.input
		for _, w in ipairs(c.watch) do
			local cur = input:code_value(w.code)
			if w.threshold then
				if math.abs(cur - w.base) > w.threshold then return w.token end
			elseif cur ~= 0 then
				return w.token
			end
		end
	end

	local function exhausted(tok) return (counts[tok] or 0) >= limit end

	local function coins_message(tok)
		local left = limit - counts[tok]
		manager.machine:popmessage(string.format('Player %s: %d coin%s left out of %d',
			tok:match('%d+'), left, left == 1 and '' or 's', limit))
	end

	local function limit_message(tok)
		log('limit reached on ' .. tok)
		coins_message(tok)
	end

	-- frames MAME keeps a coin input active once pressed
	local function impulse(field)
		if coin_impulse < 0 then return 0 end
		return coin_impulse > 0 and coin_impulse or field.impulse
	end

	-- A coin goes through the field, so coindrop hears it, with the lockout
	-- lifted so that the game's own coin lockout still applies. First a frame
	-- with the input released: MAME starts the impulse of a coin input when it
	-- goes down, and may have last seen it down, held by the player.
	local function prepare_coin(tok, c)
		c.live = live_fields(tok, c)
		for _, f in ipairs(c.live) do f.live.lockout = false end
		c.armed = true
	end

	-- long enough for MAME to finish the impulse of the field
	local function insert_coin(c)
		c.armed = false
		c.pulse, c.delivered = PULSE_FRAMES, false
		for _, f in ipairs(c.live) do
			f:set_value(1)
			c.pulse = math.max(c.pulse, impulse(f) + 1)
		end
	end

	local function seen_by_game(c)
		for _, f in ipairs(c.live) do
			if (f.port:read() & f.mask) ~= (f.defvalue & f.mask) then return true end
		end
		return false
	end

	-- a coin only counts if it reached the game
	local function coin_done(tok, c)
		for _, f in ipairs(c.live) do f.live.lockout = true end
		c.gap = GAP_FRAMES
		if not c.delivered then
			log('coin refused by the game on ' .. tok)
			manager.machine:popmessage('Coins not accepted yet')
			return
		end
		counts[tok] = (counts[tok] or 0) + 1
		log(string.format('coin %d/%d on %s', counts[tok], limit, tok))
		if exhausted(tok) then
			limit_message(tok)
		else
			coins_message(tok)
		end
	end

	-- taps where a CPU reads a coin port, to see when the game polls its coins
	local function install_taps()
		local ports = {}
		for _, c in pairs(coins) do
			for _, p in ipairs(c.places) do ports[p.port.tag] = true end
		end
		for _, dev in pairs(manager.machine.devices) do
			for _, sp in pairs(dev.spaces) do
				local map = sp.map
				for _, e in ipairs(map and map.entries or {}) do
					local tag = e.read.handlertype == 'port' and e.read.tag
					if tag and ports[tag:sub(1, 1) == ':' and tag or ':' .. tag] then
						table.insert(taps, sp:install_read_tap(e.address_start, e.address_end, 'coinlimit',
							function() reads = reads + 1 end))
					end
				end
			end
		end
	end

	-- boards ignore coins during their self test, run again on every reset
	local function start_wait()
		waiting = true
		wait_start = now()
		reads = 0
		polled_at = nil
	end

	local function end_wait(reason)
		waiting = false
		log(string.format('coins accepted after %.1f s (%s)', now() - wait_start, reason))
	end

	local function init_machine()
		local name = emu.romname()
		if name ~= session then
			-- another system, or back from the system selection menu: a new game
			-- session. A hard reset of the game keeps its coins and its limit.
			session, counts = name, {}
			setting = read_setting()
			session_limit = setting
		end
		limit, problem = 0, nil
		coins, coin_items, coin_keys, blocked = {}, {}, {}, {}
		if session_limit <= 0 then return end
		coin_impulse = tonumber(manager.machine.options.entries.coin_impulse:value()) or 0

		local n, first = 0, nil
		for _, port in pairs(manager.machine.ioport.ports) do
			for _, field in pairs(port.fields) do
				local tok = coin_token(field)
				if tok then
					if not coins[tok] then
						coins[tok] = { fields = {}, places = {}, live = {}, held = false, armed = false, pending = 0, pulse = 0, gap = 0 }
						n = n + 1
					end
					table.insert(coins[tok].fields, field)
					table.insert(coins[tok].places, { port = port, mask = field.mask })
					first = first or field
				end
			end
		end
		if n == 0 then problem = 'this system has no coin slot'; return end
		if first.live.lockout == nil then
			disable('this MAME has no coin lockout for plugins', 'field.live.lockout is not exposed to Lua, see README.md')
			return
		end

		limit = session_limit
		read_inputs()
		set_lockout(true)
		install_taps()
		blind = #taps == 0
		log(string.format('limit %d coin(s) per coin slot, %d coin slot(s), %d read tap(s)', limit, n, #taps))
	end

	subs.reset = emu.add_machine_reset_notifier(function()
		if not started then
			started = true
			local ok, err = pcall(init_machine)
			if not ok then disable('error, see the log', err) end
		end
		if limit > 0 then start_wait() end
	end)

	subs.stop = emu.add_machine_stop_notifier(function()
		-- a hard reset brings a new machine, set up again
		started = false
		remove_taps()
		coins, blocked = {}, {}
	end)

	-- settings changed during the game: the coin buttons, and which field of a
	-- slot is in use
	local function refresh()
		for _, c in pairs(coins) do
			if c.held or c.armed or c.pulse > 0 then return end
		end
		read_inputs()
		set_lockout(true)
	end

	local function update()
		frame = frame + 1
		if waiting then
			-- polled on two close frames, without a busy-wait loop in between
			local polled = false
			if reads > BUSY_READS then
				polled_at = nil
			elseif reads > 0 then
				polled = polled_at ~= nil and frame - polled_at <= 10
				polled_at = frame
			end
			reads = 0
			local waited = now() - wait_start
			if polled then
				end_wait('game reads its coin inputs')
			elseif blind and waited >= BLIND_WAIT then
				end_wait('fixed delay, coin reads not watched')
			elseif waited >= MAX_WAIT then
				end_wait('timeout')
			end
		end
		if frame % REFRESH_FRAMES == 0 then refresh() end
		if #blocked > 0 then release_inputs() end

		local input = manager.machine.input
		for tok, c in pairs(coins) do
			if c.pulse > 0 then
				c.delivered = c.delivered or seen_by_game(c)
				c.pulse = c.pulse - 1
				-- released a frame before the lockout is back, so MAME sees the release
				if c.pulse == 1 then
					for _, f in ipairs(c.live) do f:clear_value() end
				end
				if c.pulse == 0 then coin_done(tok, c) end
			elseif c.gap > 0 then
				c.gap = c.gap - 1
			end
			if input:seq_pressed(c.seq) then
				if not c.held then
					c.held, c.combo, c.watch = true, nil, snapshot(c)
				end
				c.combo = c.combo or other_input_used(c)
			elseif c.held then
				c.held = false
				if c.combo then
					log('hotkey combination on ' .. tok .. ' (' .. c.combo .. '), no coin inserted')
				else
					c.pending = c.pending + 1
				end
			end
			-- one coin at a time: a press during a coin waits for the gap, and
			-- for the button to be up
			if c.armed then
				insert_coin(c)
			elseif c.pending > 0 and c.pulse == 0 and c.gap == 0 and not c.held then
				c.pending = c.pending - 1
				if waiting then
					manager.machine:popmessage('Coins not accepted yet')
				elseif exhausted(tok) then
					limit_message(tok)
				else
					prepare_coin(tok, c)
				end
			end
		end
	end

	subs.frame = emu.add_machine_frame_notifier(function()
		-- frames go on while MAME is paused, the game and its inputs do not
		if limit <= 0 or manager.machine.paused then return end
		local ok, err = pcall(update)
		if not ok then disable('error, see the log', err) end
	end)

	-- Plugin Options menu: the limit changes for the next game session, so that
	-- it cannot be raised during a game
	local function populate_menu()
		if not setting then setting = read_setting() end
		local items = {
			{ 'Coin Limit Options', '', 'off' },
			{ '---', '', '' },
			{ 'Coins per coin slot', setting > 0 and tostring(setting) or 'Off',
				(setting > 0 and 'l' or '') .. (setting < MAX_LIMIT and 'r' or '') } }
		if setting ~= session_limit then
			table.insert(items, { 'Applies from the next game session', '', 'off' })
		end
		if problem and session_limit > 0 then
			table.insert(items, { 'Not applied now: ' .. problem, '', 'off' })
		end
		return items
	end

	local function handle_menu(index, event)
		if index ~= 3 then return false end
		local new = setting
		if event == 'left' then new = math.max(0, setting - 1)
		elseif event == 'right' then new = math.min(MAX_LIMIT, setting + 1)
		elseif event == 'clear' then new = 0 end
		if new == setting then return false end
		setting = new
		save_setting()
		return true
	end

	emu.register_menu(handle_menu, populate_menu, 'Coin Limit')
end

return exports
