-- UNVERIFIED: Hyprland 0.57+ configuration keys and live reload.
-- Lua data only. No compositor calls.
local base = os.getenv("XDG_CONFIG_HOME")
if not base or base:sub(1, 1) ~= "/" then
    base = assert(os.getenv("HOME")) .. "/.config"
end
return dofile(base .. "/syntaxos/generated/theme.lua")
