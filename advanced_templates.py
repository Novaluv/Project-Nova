"""Original Luau creation exercises. Each entry returns a reusable module."""

TEMPLATES = {
    "Spring": ("Create a frame-rate independent damped scalar spring with reset and impulse.", """
local Spring = {}
Spring.__index = Spring

function Spring.new(value, frequency, damping)
    return setmetatable({position = value, velocity = 0, target = value,
        frequency = frequency or 4, damping = damping or 0.8}, Spring)
end

function Spring:Reset(value)
    self.position, self.target, self.velocity = value, value, 0
end

function Spring:Impulse(amount)
    self.velocity += amount
end

function Spring:Step(dt)
    -- Small substeps keep the integration stable during slow frames.
    local remaining = math.clamp(dt, 0, 0.1)
    while remaining > 0 do
        local h = math.min(remaining, 1 / 120)
        local w = 2 * math.pi * self.frequency
        local a = w * w * (self.target - self.position) - 2 * self.damping * w * self.velocity
        self.velocity += a * h
        self.position += self.velocity * h
        remaining -= h
    end
    return self.position
end

return Spring
"""),
    "Bezier": ("Create a cubic Bezier path module with position, tangent and an arc-length lookup.", """
local Path = {}
Path.__index = Path

function Path.new(a, b, c, d, samples)
    local self = setmetatable({points = {a, b, c, d}, lengths = {0}}, Path)
    local count = math.clamp(math.floor(samples or 64), 8, 256)
    self.count = count
    local previous, length = a, 0
    for i = 1, count do
        local point = self:At(i / count)
        length += (point - previous).Magnitude
        self.lengths[i + 1] = length
        previous = point
    end
    self.length = length
    return self
end

function Path:At(t)
    t = math.clamp(t, 0, 1)
    local p = self.points
    local u = 1 - t
    return p[1]*u^3 + p[2]*3*u^2*t + p[3]*3*u*t^2 + p[4]*t^3
end

function Path:Tangent(t)
    t = math.clamp(t, 0, 1)
    local p, u = self.points, 1 - t
    return (p[2]-p[1])*3*u^2 + (p[3]-p[2])*6*u*t + (p[4]-p[3])*3*t^2
end

function Path:AtDistance(distance)
    if self.length <= 0 then return self:At(0) end
    distance = math.clamp(distance, 0, self.length)
    local lo, hi = 1, self.count + 1
    while hi - lo > 1 do
        local mid = math.floor((lo + hi) / 2)
        if self.lengths[mid] < distance then lo = mid else hi = mid end
    end
    local span = self.lengths[hi] - self.lengths[lo]
    local fraction = span > 0 and (distance - self.lengths[lo]) / span or 0
    return self:At((lo - 1 + fraction) / self.count)
end

return Path
"""),
    "StateMachine": ("Create a state machine with enter, exit, update and queued transitions.", """
local Machine = {}
Machine.__index = Machine

function Machine.new(states)
    return setmetatable({states = states, current = nil, pending = nil}, Machine)
end

function Machine:Request(name)
    assert(self.states[name], "Unknown state")
    self.pending = name
end

function Machine:Step(dt, context)
    local nextState = self.pending
    self.pending = nil
    if nextState and nextState ~= self.current then
        local old = self.current and self.states[self.current]
        if old and old.Exit then old.Exit(context, nextState) end
        self.current = nextState
        local state = self.states[nextState]
        if state.Enter then state.Enter(context) end
    end
    local state = self.current and self.states[self.current]
    if state and state.Update then state.Update(context, dt) end
end

return Machine
"""),
    "Scope": ("Create a cleanup scope for Roblox connections, instances and cleanup functions.", """
local Scope = {}
Scope.__index = Scope

function Scope.new()
    return setmetatable({items = {}, closed = false}, Scope)
end

local function dispose(item)
    if typeof(item) == "RBXScriptConnection" then
        item:Disconnect()
    elseif typeof(item) == "Instance" then
        item:Destroy()
    elseif type(item) == "function" then
        item()
    else
        error("Unsupported cleanup item")
    end
end

function Scope:Add(item)
    if self.closed then dispose(item) else table.insert(self.items, item) end
    return item
end

function Scope:Destroy()
    if self.closed then return end
    self.closed = true
    for i = #self.items, 1, -1 do
        local ok, err = pcall(dispose, self.items[i])
        if not ok then warn(err) end
    end
    table.clear(self.items)
end

return Scope
"""),
    "OrbitMotion": ("Create an orbit motion module that positions visual objects along an animated tilted orbit.", """
local Orbit = {}
Orbit.__index = Orbit

function Orbit.new(radius, speed, tilt)
    return setmetatable({radius = radius, speed = speed, tilt = tilt, phase = 0}, Orbit)
end

function Orbit:Step(dt, center, offset)
    self.phase = (self.phase + self.speed * dt) % (2 * math.pi)
    local angle = self.phase + (offset or 0)
    local rotation = CFrame.Angles(self.tilt or 0, 0, 0)
    local localPoint = Vector3.new(math.cos(angle)*self.radius, 0, math.sin(angle)*self.radius)
    return center + rotation:VectorToWorldSpace(localPoint)
end

return Orbit
"""),
    "Sequence": ("Create a cancellable timed animation sequence with normalized progress callbacks.", """
local RunService = game:GetService("RunService")
local Sequence = {}
Sequence.__index = Sequence

function Sequence.new()
    return setmetatable({connection = nil, generation = 0}, Sequence)
end

function Sequence:Cancel()
    self.generation += 1
    local connection = self.connection
    if connection then
        connection:Disconnect()
        self.connection = nil
    end
end

function Sequence:Play(duration, update, complete)
    self:Cancel()
    local generation = self.generation
    if duration <= 0 then
        update(1)
        if complete then
            complete()
        end
        return
    end
    local elapsed = 0
    update(0)
    if generation ~= self.generation then
        return
    end
    self.connection = RunService.Heartbeat:Connect(function(dt)
        if generation ~= self.generation then
            return
        end
        elapsed += dt
        local progress = math.min(elapsed / duration, 1)
        update(progress)
        if generation ~= self.generation then
            return
        end
        if progress >= 1 then
            self:Cancel()
            if complete then
                complete()
            end
        end
    end)
end

return Sequence
"""),
    "TrailPath": ("Create a curved Beam visual with invisible anchors, animated control curves and cleanup.", """
local TrailPath = {}
TrailPath.__index = TrailPath

function TrailPath.new(parent, color)
    local folder = Instance.new("Folder")
    folder.Name = "CurvedVisual"
    folder.Parent = parent
    local function anchor()
        local part = Instance.new("Part")
        part.Anchored = true
        part.Transparency = 1
        part.CanCollide = false
        part.CanTouch = false
        part.CanQuery = false
        part.Parent = folder
        local attachment = Instance.new("Attachment")
        attachment.Parent = part
        return attachment
    end
    local a, b = anchor(), anchor()
    local beam = Instance.new("Beam")
    beam.Attachment0, beam.Attachment1 = a, b
    beam.Color = ColorSequence.new(color)
    beam.FaceCamera = true
    beam.Segments = 32
    beam.LightEmission = 0.8
    beam.Parent = folder
    return setmetatable({folder = folder, a = a, b = b, beam = beam, age = 0}, TrailPath)
end

function TrailPath:Step(dt, startPoint, endPoint, bend)
    self.age += dt
    local delta = endPoint - startPoint
    local direction = delta.Magnitude > 0.001 and delta.Unit or Vector3.zAxis
    self.a.Parent.CFrame = CFrame.lookAt(startPoint, startPoint + direction)
    self.b.Parent.CFrame = CFrame.lookAt(endPoint, endPoint + direction)
    local wave = math.sin(self.age * 5)
    self.beam.CurveSize0 = bend * (0.8 + 0.2 * wave)
    self.beam.CurveSize1 = -self.beam.CurveSize0
end

function TrailPath:Destroy()
    self.folder:Destroy()
end

return TrailPath
"""),
    "ObjectPool": ("Create a reusable Roblox instance pool with bounded idle storage and explicit release.", """
local Pool = {}
Pool.__index = Pool

function Pool.new(factory, reset, maxIdle)
    return setmetatable({factory = factory, reset = reset, maxIdle = maxIdle or 32,
        idle = {}, active = {}, closed = false}, Pool)
end

function Pool:Acquire()
    assert(not self.closed, "Pool is closed")
    local item = table.remove(self.idle) or self.factory()
    self.active[item] = true
    return item
end

function Pool:Release(item)
    if not self.active[item] then
        return false
    end
    self.active[item] = nil
    local ok, err = pcall(self.reset, item)
    if not ok then
        item:Destroy()
        warn(err)
    elseif self.closed or #self.idle >= self.maxIdle then
        item:Destroy()
    else
        table.insert(self.idle, item)
    end
    return true
end

function Pool:Destroy()
    self.closed = true
    for item in pairs(self.active) do
        item:Destroy()
    end
    for _, item in ipairs(self.idle) do
        item:Destroy()
    end
    table.clear(self.active)
    table.clear(self.idle)
end

return Pool
"""),
    "CameraImpulse": ("Create a decaying camera offset module that supports overlapping impulses without accumulating drift.", """
local Impulse = {}
Impulse.__index = Impulse

function Impulse.new()
    return setmetatable({bursts = {}, time = 0}, Impulse)
end

function Impulse:Add(amplitude, duration, frequency)
    if duration <= 0 then
        return
    end
    table.insert(self.bursts, {amplitude = amplitude, duration = duration,
        frequency = frequency or 12, start = self.time, seed = #self.bursts + 1})
end

function Impulse:Step(dt)
    self.time += math.max(dt, 0)
    local offset = Vector3.zero
    for i = #self.bursts, 1, -1 do
        local burst = self.bursts[i]
        local age = self.time - burst.start
        if age >= burst.duration then
            table.remove(self.bursts, i)
        else
            local envelope = (1 - age / burst.duration)^2
            local t = age * burst.frequency
            local noise = Vector3.new(math.noise(t, burst.seed, 0),
                math.noise(0, t, burst.seed), math.noise(burst.seed, 0, t))
            offset += noise * burst.amplitude * envelope
        end
    end
    return offset
end

return Impulse
"""),
    "Timeline": ("Create a seekable timeline that fires ordered events once as time advances and supports resetting.", """
local Timeline = {}
Timeline.__index = Timeline

function Timeline.new(events)
    local ordered = table.clone(events)
    table.sort(ordered, function(a, b)
        return a.time < b.time
    end)
    return setmetatable({events = ordered, cursor = 1, time = 0}, Timeline)
end

function Timeline:Reset()
    self.cursor, self.time = 1, 0
end

function Timeline:Seek(time)
    self.time = math.max(time, 0)
    self.cursor = 1
    while self.cursor <= #self.events and self.events[self.cursor].time < self.time do
        self.cursor += 1
    end
end

function Timeline:Step(dt)
    self.time += math.max(dt, 0)
    while self.cursor <= #self.events do
        local event = self.events[self.cursor]
        if event.time > self.time then
            break
        end
        self.cursor += 1
        event.callback(self.time - event.time)
    end
end

return Timeline
"""),
    "BallisticPath": ("Create an analytical projectile trajectory module with position, velocity and duration-independent sampling.", """
local Trajectory = {}
Trajectory.__index = Trajectory

function Trajectory.new(origin, velocity, acceleration)
    return setmetatable({origin = origin, velocity = velocity,
        acceleration = acceleration or Vector3.new(0, -workspace.Gravity, 0)}, Trajectory)
end

function Trajectory:Position(time)
    return self.origin + self.velocity * time + self.acceleration * (0.5 * time * time)
end

function Trajectory:Velocity(time)
    return self.velocity + self.acceleration * time
end

function Trajectory:Segment(fromTime, toTime)
    local a, b = self:Position(fromTime), self:Position(toTime)
    return a, b - a
end

return Trajectory
"""),
}
