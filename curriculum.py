"""Prompt/solution curriculum for Nova.

Generates endless (prompt, verified Luau solution) pairs in two styles - casual human requests
and terse Roblox-style specs - plus pairs mined from the developer's own project.
Every solution carries `must` regexes that act as a cheap semantic test.
Run `python curriculum.py` to self-test every template.
"""
import hashlib
import random
import re
import sys
from pathlib import Path
from string import Template as T
from xml.etree import ElementTree as ET
from luau_check import analyze, check


def tabs(code):
    return re.sub(r"(?m)^((?: {4})+)", lambda m: "\t" * (len(m.group(1)) // 4),
                  code).strip("\n") + "\n"


def mk(template, **values):
    return tabs(T(template).substitute(**values))


def humanize(r, text):
    if r.random() < .5:
        text = text[0].lower() + text[1:]
    text = r.choice(["", "", "please ", "can you ", "i need you to ", "hey nova, ", "quick one: "]) + text
    return text.rstrip(".") if r.random() < .5 else text


def t_cooldown(r):
    secs = r.choice([0.5, 1, 1.5, 2, 3, 5, 8, 10])
    name = r.choice(["Cooldown", "AbilityTimer", "Limiter", "Debounce"])
    human = [f"Write a {name} module with a {secs} second default that tells me if an ability is ready",
             f"make a reusable {name} class for ability cooldowns, default {secs}s",
             f"I need a cooldown timer module with ready, start and remaining time methods ({secs} seconds default)"]
    spec = f"ModuleScript {name}: new(duration={secs}), :Ready(), :Start(), :Remaining()"
    code = mk('''
local $name = {}
$name.__index = $name

function $name.new(duration: number?)
    return setmetatable({
        duration = duration or $secs,
        last = -math.huge,
    }, $name)
end

function $name:Ready(): boolean
    return os.clock() - self.last >= self.duration
end

function $name:Start(): boolean
    if not self:Ready() then
        return false
    end
    self.last = os.clock()
    return true
end

function $name:Remaining(): number
    return math.max(0, self.duration - (os.clock() - self.last))
end

return $name
''', name=name, secs=secs)
    return human, spec, code, [r"os\.clock", rf"function {name}:Ready", rf"return {name}"]


def t_tween(r):
    part = r.choice(["Door", "Platform", "Gate", "Lift", "Bridge", "Crystal"])
    dur = r.choice([0.5, 1, 1.5, 2, 3])
    style = r.choice(["Quad", "Sine", "Bounce", "Elastic", "Back", "Linear"])
    way = r.choice(["In", "Out", "InOut"])
    prop, value, verb = r.choice([
        ("Transparency", "1", "fade out"), ("Position", "part.Position + Vector3.new(0, 10, 0)", "raise"),
        ("Size", "part.Size * 2", "double the size of"), ("Color", "Color3.fromRGB(255, 80, 40)", "turn orange")])
    human = [f"{verb} the {part} in workspace over {dur} seconds with a {style} tween",
             f"tween {part}'s {prop} using TweenService ({dur}s, {style} {way})"]
    spec = f"Script: TweenService {part}.{prop} -> {value}, {dur}s, {style}/{way}"
    code = mk('''
local TweenService = game:GetService("TweenService")

local part = workspace:WaitForChild("$part")

local info = TweenInfo.new($dur, Enum.EasingStyle.$style, Enum.EasingDirection.$way)
local tween = TweenService:Create(part, info, { $prop = $value })

tween:Play()
tween.Completed:Wait()
''', part=part, dur=dur, style=style, way=way, prop=prop, value=value)
    return human, spec, code, [r"TweenService", r":Create\(", r":Play\(", prop]


def t_touch(r):
    dmg = r.choice([5, 10, 15, 25, 50])
    cd = r.choice([0.5, 1, 2, 3])
    human = [f"make a part that deals {dmg} damage when a player touches it, with a {cd} second cooldown per player",
             f"damage brick script: {dmg} damage on touch, debounce {cd}s"]
    spec = f"Script (child of Part): Touched -> Humanoid:TakeDamage({dmg}), per-humanoid cooldown {cd}s"
    code = mk('''
local part = script.Parent
local DAMAGE = $dmg
local COOLDOWN = $cd
local lastHit = setmetatable({}, { __mode = "k" })

part.Touched:Connect(function(hit)
    local character = hit.Parent
    local humanoid = character and character:FindFirstChildOfClass("Humanoid")
    if not humanoid or humanoid.Health <= 0 then
        return
    end

    local now = os.clock()
    if lastHit[humanoid] and now - lastHit[humanoid] < COOLDOWN then
        return
    end
    lastHit[humanoid] = now

    humanoid:TakeDamage(DAMAGE)
end)
''', dmg=dmg, cd=cd)
    return human, spec, code, [r"\.Touched", r":TakeDamage\(", r"FindFirstChildOfClass"]


def t_remote(r):
    remote = r.choice(["CastSpell", "UseAbility", "FireWeapon", "DashRequest"])
    dist = r.choice([30, 50, 100, 150])
    cd = r.choice([0.5, 1, 2])
    human = [f"server handler for the {remote} RemoteEvent that checks the player is within {dist} studs of the target and allows one call every {cd}s",
             f"how do I validate a {remote} remote on the server? check argument type, distance ({dist} studs) and cooldown"]
    spec = f"ServerScript: {remote}.OnServerEvent(player, targetPosition) validate Vector3, max distance {dist}, cooldown {cd}"
    code = mk('''
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")

local remote = ReplicatedStorage:WaitForChild("$remote") :: RemoteEvent
local MAX_DISTANCE = $dist
local COOLDOWN = $cd
local lastFired = {}

remote.OnServerEvent:Connect(function(player: Player, targetPosition: Vector3)
    if typeof(targetPosition) ~= "Vector3" then
        return
    end

    local character = player.Character
    local root = character and character:FindFirstChild("HumanoidRootPart")
    if not root then
        return
    end
    if (root.Position - targetPosition).Magnitude > MAX_DISTANCE then
        return
    end

    local now = os.clock()
    if lastFired[player] and now - lastFired[player] < COOLDOWN then
        return
    end
    lastFired[player] = now

    -- apply the ability at targetPosition
end)

Players.PlayerRemoving:Connect(function(player)
    lastFired[player] = nil
end)
''', remote=remote, dist=dist, cd=cd)
    return human, spec, code, [r"OnServerEvent", r"typeof\(", r"Magnitude", r"PlayerRemoving"]


def t_leaderstats(r):
    stat = r.choice(["Coins", "Points", "Kills", "Gems", "Wins"])
    start = r.choice([0, 10, 100])
    human = [f"create leaderstats with a {stat} value that starts at {start} when a player joins",
             f"script that gives every player a {stat} stat on the leaderboard, starting at {start}"]
    spec = f"ServerScript: PlayerAdded -> leaderstats folder, IntValue {stat}={start}"
    code = mk('''
local Players = game:GetService("Players")

local function setup(player: Player)
    local leaderstats = Instance.new("Folder")
    leaderstats.Name = "leaderstats"
    leaderstats.Parent = player

    local value = Instance.new("IntValue")
    value.Name = "$stat"
    value.Value = $start
    value.Parent = leaderstats
end

Players.PlayerAdded:Connect(setup)
for _, player in Players:GetPlayers() do
    setup(player)
end
''', stat=stat, start=start)
    return human, spec, code, [r"leaderstats", r"PlayerAdded", r"IntValue", stat]


def t_raycast(r):
    dist = r.choice([20, 50, 100, 200])
    human = [f"cast a ray {dist} studs forward from a part and return where it hits, ignoring the part's own model",
             f"raycast forward {dist} studs with RaycastParams that exclude the caster"]
    spec = f"function castForward(origin: BasePart, distance={dist}) -> Vector3? using workspace:Raycast"
    code = mk('''
local function castForward(origin: BasePart, distance: number): Vector3?
    local params = RaycastParams.new()
    params.FilterType = Enum.RaycastFilterType.Exclude
    params.FilterDescendantsInstances = { origin.Parent }

    local result = workspace:Raycast(origin.Position, origin.CFrame.LookVector * distance, params)
    if result then
        return result.Position
    end
    return nil
end

local hit = castForward(script.Parent, $dist)
print(hit)
''', dist=dist)
    return human, spec, code, [r":Raycast\(", r"RaycastParams", r"LookVector"]


def t_particles(r):
    count = r.choice([10, 20, 30, 50, 100])
    life = r.choice([0.5, 1, 1.5, 2])
    name, (red, green, blue) = r.choice([("fire", (255, 120, 30)), ("ice", (120, 200, 255)),
                                         ("poison", (90, 220, 80)), ("lightning", (255, 240, 120)),
                                         ("shadow", (70, 40, 110))])
    s1, s2 = r.choice([(5, 10), (10, 20), (20, 35)])
    human = [f"emit a {name} particle burst of {count} particles that lives {life} seconds, then cleans itself up",
             f"function that spawns a one-shot {name} ParticleEmitter ({count} particles)"]
    spec = f"burst(parent): ParticleEmitter color=({red},{green},{blue}) lifetime={life} count={count} Rate=0 then Destroy"
    code = mk('''
local function burst(parent: Instance)
    local emitter = Instance.new("ParticleEmitter")
    emitter.Color = ColorSequence.new(Color3.fromRGB($red, $green, $blue))
    emitter.Lifetime = NumberRange.new($life)
    emitter.Speed = NumberRange.new($s1, $s2)
    emitter.Rate = 0
    emitter.Parent = parent
    emitter:Emit($count)

    task.delay($life + 0.5, function()
        emitter:Destroy()
    end)
end

burst(script.Parent)
''', red=red, green=green, blue=blue, life=life, s1=s1, s2=s2, count=count)
    return human, spec, code, [r"ParticleEmitter", r":Emit\(", r":Destroy\("]


def t_spin(r):
    speed = r.choice([45, 90, 180, 360])
    axis, angles = r.choice([("Y", "0, SPEED * dt, 0"), ("X", "SPEED * dt, 0, 0"), ("Z", "0, 0, SPEED * dt")])
    human = [f"spin a part around the {axis} axis at {speed} degrees per second",
             f"rotate script.Parent on {axis} at {speed} deg/s using Heartbeat"]
    spec = f"Script: Heartbeat rotate part axis={axis} speed={speed}deg/s"
    code = mk('''
local RunService = game:GetService("RunService")

local part = script.Parent
local SPEED = math.rad($speed)

RunService.Heartbeat:Connect(function(dt)
    part.CFrame = part.CFrame * CFrame.Angles($angles)
end)
''', speed=speed, angles=angles)
    return human, spec, code, [r"Heartbeat", r"CFrame\.Angles", r"math\.rad"]


def t_debris(r):
    size = r.choice([1, 2, 4])
    life = r.choice([2, 3, 5, 10])
    human = [f"spawn a {size}x{size}x{size} part at a position and auto delete it after {life} seconds",
             f"function that creates a temporary part and uses Debris to remove it after {life}s"]
    spec = f"spawnPart(position: Vector3) size={size} Debris:AddItem({life})"
    code = mk('''
local Debris = game:GetService("Debris")

local function spawnPart(position: Vector3): Part
    local part = Instance.new("Part")
    part.Size = Vector3.new($size, $size, $size)
    part.Anchored = false
    part.Position = position
    part.Parent = workspace

    Debris:AddItem(part, $life)
    return part
end

spawnPart(Vector3.new(0, 10, 0))
''', size=size, life=life)
    return human, spec, code, [r"Debris", r":AddItem\(", r"Instance\.new"]


def t_datastore(r):
    store = r.choice(["PlayerData", "Stats_v1", "SaveData"])
    stat = r.choice(["Coins", "Points", "Level", "Gems"])
    start = r.choice([0, 1, 100])
    human = [f"save and load player data ({stat} starting at {start}) with DataStoreService and pcall",
             f"datastore script for the {store} store that loads on join and saves on leave without crashing on errors"]
    spec = f"ServerScript: DataStore {store}, default {{{stat}={start}}}, pcall GetAsync/SetAsync, PlayerAdded/PlayerRemoving"
    code = mk('''
local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")

local store = DataStoreService:GetDataStore("$store")
local DEFAULT = { $stat = $start }
local sessions = {}

local function load(player: Player)
    local ok, data = pcall(function()
        return store:GetAsync("Player_" .. player.UserId)
    end)
    if not ok then
        warn("Failed to load data for " .. player.Name)
        return table.clone(DEFAULT)
    end
    return data or table.clone(DEFAULT)
end

local function save(player: Player, data)
    local ok, err = pcall(function()
        store:SetAsync("Player_" .. player.UserId, data)
    end)
    if not ok then
        warn("Failed to save data: " .. tostring(err))
    end
end

Players.PlayerAdded:Connect(function(player)
    sessions[player] = load(player)
end)

Players.PlayerRemoving:Connect(function(player)
    local data = sessions[player]
    if data then
        save(player, data)
        sessions[player] = nil
    end
end)
''', store=store, stat=stat, start=start)
    return human, spec, code, [r"GetDataStore", r"pcall", r":GetAsync\(", r":SetAsync\(", r"PlayerRemoving"]


def t_key(r):
    key = r.choice(["E", "F", "Q", "R", "G", "LeftShift"])
    human = [f"toggle a flag when the player presses {key}, ignoring chat and UI input",
             f"UserInputService handler for the {key} key"]
    spec = f"LocalScript: InputBegan KeyCode.{key} toggles active, respect gameProcessed"
    code = mk('''
local UserInputService = game:GetService("UserInputService")

local active = false

UserInputService.InputBegan:Connect(function(input: InputObject, gameProcessed: boolean)
    if gameProcessed then
        return
    end
    if input.KeyCode == Enum.KeyCode.$key then
        active = not active
        print("$key toggled", active)
    end
end)
''', key=key)
    return human, spec, code, [r"InputBegan", rf"KeyCode\.{key}", r"gameProcessed"]


def t_prompt(r):
    action = r.choice(["Open", "Pick up", "Talk", "Use", "Activate"])
    hold = r.choice([0, 0.5, 1, 2])
    dist = r.choice([6, 8, 10, 12])
    human = [f"add a ProximityPrompt that says '{action}' with a {hold} second hold and {dist} stud range",
             f"make an interaction prompt for '{action}' and print who triggered it"]
    spec = f"Script: ProximityPrompt ActionText='{action}' HoldDuration={hold} MaxActivationDistance={dist} Triggered(player)"
    code = mk('''
local prompt = Instance.new("ProximityPrompt")
prompt.ActionText = "$action"
prompt.HoldDuration = $hold
prompt.MaxActivationDistance = $dist
prompt.Parent = script.Parent

prompt.Triggered:Connect(function(player: Player)
    print(player.Name .. " used $action")
end)
''', action=action, hold=hold, dist=dist)
    return human, spec, code, [r"ProximityPrompt", r"\.Triggered", r"HoldDuration"]


def t_speed(r):
    speed = r.choice([24, 32, 40, 50])
    dur = r.choice([3, 5, 8, 10])
    human = [f"temporary speed boost to {speed} walkspeed for {dur} seconds that restores the normal speed",
             f"function boost(humanoid) sets WalkSpeed {speed} for {dur}s then reverts"]
    spec = f"ModuleScript: boost(humanoid) WalkSpeed={speed} duration={dur}s revert via task.delay"
    code = mk('''
local SPEED = $speed
local DURATION = $dur

local function boost(humanoid: Humanoid)
    if humanoid:GetAttribute("BaseSpeed") == nil then
        humanoid:SetAttribute("BaseSpeed", humanoid.WalkSpeed)
    end
    humanoid.WalkSpeed = SPEED

    task.delay(DURATION, function()
        if humanoid.Parent then
            humanoid.WalkSpeed = humanoid:GetAttribute("BaseSpeed")
        end
    end)
end

return boost
''', speed=speed, dur=dur)
    return human, spec, code, [r"WalkSpeed", r"task\.delay", r"return boost"]


def t_beam(r):
    width = r.choice([0.2, 0.5, 1, 2])
    name, (red, green, blue) = r.choice([("fire", (255, 120, 30)), ("ice", (120, 200, 255)),
                                         ("energy", (150, 90, 255)), ("nature", (90, 220, 80))])
    human = [f"connect two attachments with a {name} colored beam {width} studs wide that faces the camera",
             f"function that creates a Beam between attachment a and b, width {width}"]
    spec = f"connect(a: Attachment, b: Attachment) Beam width={width} color=({red},{green},{blue}) FaceCamera"
    code = mk('''
local function connect(a: Attachment, b: Attachment): Beam
    local beam = Instance.new("Beam")
    beam.Attachment0 = a
    beam.Attachment1 = b
    beam.Width0 = $width
    beam.Width1 = $width
    beam.Color = ColorSequence.new(Color3.fromRGB($red, $green, $blue))
    beam.FaceCamera = true
    beam.Parent = a.Parent
    return beam
end

return connect
''', width=width, red=red, green=green, blue=blue)
    return human, spec, code, [r"Instance\.new\(\"Beam\"\)", r"Attachment0", r"Attachment1", r"FaceCamera"]


def t_orbit(r):
    count = r.choice([3, 4, 6, 8])
    radius = r.choice([4, 6, 8])
    speed = r.choice([1, 2, 3])
    human = [f"make {count} neon parts orbit around a character at radius {radius} and clean up when the character is gone",
             f"orbiting VFX: {count} parts circling the caster's HumanoidRootPart, speed {speed}"]
    spec = f"orbit(character: Model) count={count} radius={radius} speed={speed} Heartbeat, cleanup on removal"
    code = mk('''
local RunService = game:GetService("RunService")

local COUNT = $count
local RADIUS = $radius
local SPEED = $speed

local function orbit(character: Model)
    local root = character:WaitForChild("HumanoidRootPart") :: BasePart
    local parts = {}

    for i = 1, COUNT do
        local part = Instance.new("Part")
        part.Size = Vector3.new(0.6, 0.6, 0.6)
        part.Anchored = true
        part.CanCollide = false
        part.Material = Enum.Material.Neon
        part.Parent = workspace
        parts[i] = part
    end

    local connection
    connection = RunService.Heartbeat:Connect(function()
        if not root.Parent then
            connection:Disconnect()
            for _, part in parts do
                part:Destroy()
            end
            return
        end

        local t = os.clock() * SPEED
        for i, part in parts do
            local angle = t + (i / COUNT) * math.pi * 2
            part.CFrame = root.CFrame * CFrame.new(math.cos(angle) * RADIUS, 0, math.sin(angle) * RADIUS)
        end
    end)

    return connection
end

return orbit
''', count=count, radius=radius, speed=speed)
    return human, spec, code, [r"Heartbeat", r"math\.cos", r"math\.sin", r":Disconnect\("]


def t_maid(r):
    name = r.choice(["Maid", "Janitor", "Cleaner"])
    human = [f"write a {name} class that cleans up connections, instances and functions",
             f"{name} module with Give and Clean for tracking things to destroy later"]
    spec = f"ModuleScript {name}: new(), :Give(item), :Clean() handles RBXScriptConnection, Instance, function"
    code = mk('''
local $name = {}
$name.__index = $name

function $name.new()
    return setmetatable({ items = {} }, $name)
end

function $name:Give(item)
    table.insert(self.items, item)
    return item
end

function $name:Clean()
    for _, item in self.items do
        if typeof(item) == "RBXScriptConnection" then
            item:Disconnect()
        elseif typeof(item) == "Instance" then
            item:Destroy()
        elseif type(item) == "function" then
            item()
        end
    end
    table.clear(self.items)
end

return $name
''', name=name)
    return human, spec, code, [r"RBXScriptConnection", r":Disconnect\(", r"table\.clear", rf"return {name}"]


TASKS = [t_cooldown, t_tween, t_touch, t_remote, t_leaderstats, t_raycast, t_particles, t_spin,
         t_debris, t_datastore, t_key, t_prompt, t_speed, t_beam, t_orbit, t_maid]


def make_pairs(n, seed=0):
    """n distinct prompt/solution pairs. Different seeds give different parameter combinations."""
    r = random.Random(seed)
    out, seen, tries = [], set(), 0
    while len(out) < n and tries < n * 30:
        tries += 1
        task = r.choice(TASKS)
        human, spec, code, must = task(r)
        prompt = spec if r.random() < .3 else humanize(r, r.choice(human))
        key = hashlib.sha1((prompt + code).encode()).hexdigest()
        if key not in seen:
            seen.add(key)
            out.append({"prompt": " ".join(prompt.split()), "code": code, "must": must,
                        "task": task.__name__[2:]})
    return out


SCRIPT_CLASSES = {"Script", "LocalScript", "ModuleScript"}
SECRET = re.compile(r"(?i)discord(app)?\.com/api/webhooks|\.ROBLOSECURITY|api[_-]?key|secret|token\s*=\s*[\"'][\w-]{16,}|"
                    r"Authorization")


def rbx_scripts(path):
    """(label, source) for every Script/LocalScript/ModuleScript in a .rbxlx/.rbxmx (XML) file."""
    out = []

    def walk(node, trail):
        for item in node.findall("Item"):
            props = item.find("Properties")
            name = (props.findtext("string[@name='Name']") if props is not None else None) or item.get("class")
            if item.get("class") in SCRIPT_CLASSES and props is not None:
                source = props.findtext("ProtectedString[@name='Source']") or ""
                if source.strip():
                    out.append(("/".join(trail + [name]) + f" ({item.get('class')})", source))
            walk(item, trail + [name])
    walk(ET.parse(path).getroot(), [])
    return out


def iter_sources(folder, max_bytes=200_000):
    """(label, text) for your own Luau: loose .lua/.luau files and scripts inside .rbxlx/.rbxmx places.
    Scripts that look like they hold secrets (webhooks, keys, tokens) are skipped."""
    for path in sorted(Path(folder).rglob("*")):
        ext = path.suffix.lower()
        try:
            if ext in (".lua", ".luau") and path.stat().st_size <= max_bytes:
                found = [(path.stem, path.read_text(encoding="utf-8-sig"))]
            elif ext in (".rbxlx", ".rbxmx") and path.stat().st_size <= 200_000_000:
                found = [(f"{path.stem}:{label}", text) for label, text in rbx_scripts(path)]
            else:
                continue
        except (UnicodeError, OSError, ET.ParseError):
            continue
        for label, text in found:
            if len(text) <= max_bytes and not SECRET.search(text):
                yield label, text


def mine_project(folder, limit=300):
    """Pairs from the developer's own Luau: top-level functions, comment (or signature) as the prompt."""
    pairs = []
    for label, text in iter_sources(folder):
        lines = text.split("\n")
        body = [l for l in lines if l.strip()]
        if 4 <= len(body) <= 60 and not check(text):  # whole small scripts teach structure
            first = lines[0].lstrip("- ").strip() if lines[0].startswith("--") else ""
            pairs.append({"prompt": (first or "write the script " + label.split("/")[-1])[:200],
                          "code": text.strip("\n") + "\n", "must": [], "task": "real"})
        _, depth, _clean = analyze(text)
        for i, line in enumerate(lines):
            m = re.match(r"^(?:local\s+)?function\s+([\w.:]+)\s*\(([^)]*)\)", line)
            if not m or (i > 0 and depth[i - 1] != (0, 0)):
                continue
            end = next((j for j in range(i, min(len(lines), i + 60)) if depth[j] == (0, 0)), None)
            if end is None or end - i < 2:
                continue
            notes = []
            k = i - 1
            while k >= 0 and lines[k].lstrip().startswith("--"):
                notes.insert(0, lines[k].lstrip("- ").strip())
                k -= 1
            prompt = " ".join(notes) or f"write the function {m.group(1)}({m.group(2).strip()})"
            code = "\n".join(lines[i:end + 1]) + "\n"
            if not check(code):
                pairs.append({"prompt": prompt[:200], "code": code, "must": [], "task": "real"})
            if len(pairs) >= limit:
                return pairs
    return pairs


if __name__ == "__main__":
    bad = 0
    pairs = make_pairs(800, 1)
    for p in pairs:
        problems = check(p["code"]) + [x for x in p["must"] if not re.search(x, p["code"])]
        if problems:
            bad += 1
            print("FAIL", p["task"], problems[:3])
    kinds = {}
    for p in pairs:
        kinds[p["task"]] = kinds.get(p["task"], 0) + 1
    print(len(pairs), "pairs,", bad, "failures;", kinds)
    for p in pairs[:3]:
        print("\n-- " + p["prompt"] + "\n" + p["code"][:260])
    sys.exit(1 if bad else 0)
