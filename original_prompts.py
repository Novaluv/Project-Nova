"""Original Luau exercises and reference solutions, independent of imported games."""
from string import Template
from textwrap import dedent

TOPICS = []


def topic(name, task, values, source):
    TOPICS.append((name, task, values, dedent(source).strip() + "\n"))


topic("SmoothRange", "Write a module that maps a number from 0–1 through smoothstep, then into a range",
      [(1, "unit scale"), (2, "small range"), (5, "small slider"), (10, "music volume scale"), (50, "UI width"), (100, "percentage scale")], """
    local Range = {}
    function Range.Map(t, minimum)
        local a = minimum or 0
        local x = math.clamp(t, 0, 1)
        local eased = x*x*(3 - 2*x)
        return a + ($v - a) * eased
    end
    return Range
""")
topic("CirclePoints", "Generate evenly spaced points on a horizontal circle",
      [(4,"square markers"),(6,"hexagon markers"),(8,"eight lamps"),(12,"clock markers"),(24,"garden markers"),(48,"fine markers")], """
    local Circle = {}
    function Circle.Points(center, radius)
        local points = {}
        for i = 0, $v - 1 do
            local angle = 2 * math.pi * i / $v
            table.insert(points, center + Vector3.new(math.cos(angle)*radius, 0, math.sin(angle)*radius))
        end
        return points
    end
    return Circle
""")
topic("SpiralPath", "Sample a rising spiral from a center point and radius",
      [(8,"short staircase"),(12,"lantern trail"),(16,"festival ribbon"),(24,"tower path"),(32,"portal ornament"),(64,"spiral sculpture")], """
    local Spiral = {}
    function Spiral.Points(center, radius, height)
        local points = {}
        for i = 0, $v do
            local t = i / $v
            local angle = t * 4 * math.pi
            table.insert(points, center + Vector3.new(radius*math.cos(angle), height*t, radius*math.sin(angle)))
        end
        return points
    end
    return Spiral
""")
topic("BezierCurve", "Sample a cubic Bezier curve between four Vector3 control points",
      [(8,"short ribbon"),(12,"menu flourish"),(16,"pet path"),(24,"rail preview"),(32,"fountain arc"),(64,"cinematic path")], """
    local Curve = {}
    function Curve.Sample(a, b, c, d)
        local points = {}
        for i = 0, $v do
            local t = i / $v
            local u = 1 - t
            points[i + 1] = a*u^3 + b*(3*u*u*t) + c*(3*u*t*t) + d*t^3
        end
        return points
    end
    return Curve
""")
topic("NumberQueue", "Implement a fixed-capacity FIFO queue that rejects new entries when full",
      [(4,"notification queue"),(8,"dialogue queue"),(12,"music queue"),(16,"quest queue"),(32,"UI event queue"),(64,"animation queue")], """
    local Queue = {}
    function Queue.new()
        local items = {}
        local first, count = 1, 0
        local queue = {}
        function queue:Push(value)
            assert(value ~= nil, "Queue does not accept nil")
            if count == $v then
                return false
            end
            items[(first + count - 1) % $v + 1] = value
            count += 1
            return true
        end
        function queue:Pop()
            if count == 0 then
                return nil
            end
            local value = items[first]
            items[first] = nil
            first = first % $v + 1
            count -= 1
            return value
        end
        return queue
    end
    return Queue
""")
topic("WeightedPicker", "Choose an index using nonnegative weights and a supplied Random object",
      [(1,"common item"),(2,"uncommon item"),(3,"rare item"),(5,"crafting material"),(8,"decoration"),(13,"collectible")], """
    local Picker = {}
    function Picker.Choose(weights, random)
        local total = 0
        for _, weight in ipairs(weights) do
            total += math.max(0, weight)
        end
        if total <= 0 then
            return nil
        end
        local roll = random:NextNumber(0, total)
        local accumulated = 0
        for i, weight in ipairs(weights) do
            accumulated += math.max(0, weight)
            if weight > 0 and roll < accumulated then
                return i
            end
        end
        return nil
    end
    Picker.DefaultWeight = $v
    return Picker
""")
topic("StackInventory", "Build an inventory counter with a maximum stack size and overflow reporting",
      [(10,"flowers"),(20,"ore"),(25,"seeds"),(50,"building blocks"),(75,"craft parts"),(100,"tokens")], """
    local Stack = {}
    function Stack.new()
        local counts = {}
        local self = {}
        function self:Add(id, amount)
            local current = counts[id] or 0
            local requested = math.max(0, math.floor(amount))
            local added = math.min(requested, $v - current)
            counts[id] = current + added
            return requested - added
        end
        function self:Count(id)
            return counts[id] or 0
        end
        return self
    end
    return Stack
""")
topic("CooldownClock", "Write a reusable timer that starts only when its cooldown has elapsed",
      [(0.5,"quick menu"),(1,"button"),(2,"emote"),(3,"gathering"),(5,"crafting"),(10,"travel")], """
    local Timer = {}
    function Timer.new()
        local nextTime = 0
        local self = {}
        function self:TryStart()
            local now = os.clock()
            if now < nextTime then
                return false
            end
            nextTime = now + $v
            return true
        end
        function self:Remaining()
            return math.max(0, nextTime - os.clock())
        end
        return self
    end
    return Timer
""")
topic("ProgressBar", "Update a GuiObject fill bar from completed units, clamped to a target",
      [(1,"loading bar"),(2,"double-width progress"),(3,"three-stage progress"),(4,"four-stage progress"),(5,"quest progress"),(10,"collection progress")], """
    local Progress = {}
    function Progress.Set(fill, completed)
        local fraction = math.clamp(completed / $v, 0, 1)
        fill.Size = UDim2.fromScale(fraction, 1)
    end
    return Progress
""")
topic("GridLayout", "Configure a scrolling inventory grid with consistent cell sizes",
      [(32,"compact icons"),(48,"small icons"),(64,"item cards"),(80,"portrait cards"),(96,"large cards"),(120,"gallery tiles")], """
    local Grid = {}
    function Grid.Attach(scroller)
        local layout = Instance.new("UIGridLayout")
        layout.CellSize = UDim2.fromOffset($v, $v)
        layout.CellPadding = UDim2.fromOffset(6, 6)
        layout.SortOrder = Enum.SortOrder.LayoutOrder
        layout.Parent = scroller
        scroller.AutomaticCanvasSize = Enum.AutomaticSize.Y
        scroller.CanvasSize = UDim2.new()
        return layout
    end
    return Grid
""")
topic("FadePanel", "Animate a frame's background transparency and cancel the previous tween",
      [(0.1,"instant-feeling toast"),(0.2,"quick menu"),(0.3,"dialogue panel"),(0.5,"settings panel"),(0.8,"title card"),(1,"slow fade")], """
    local TweenService = game:GetService("TweenService")
    local Fade = {}
    function Fade.new(frame)
        local active
        local self = {}
        function self:SetVisible(visible)
            if active then
                active:Cancel()
            end
            if visible then
                frame.Visible = true
            end
            active = TweenService:Create(frame, TweenInfo.new($v), {
                BackgroundTransparency = visible and 0 or 1
            })
            local current = active
            current.Completed:Once(function(state)
                if active == current and state == Enum.PlaybackState.Completed and not visible then
                    frame.Visible = false
                end
            end)
            current:Play()
        end
        return self
    end
    return Fade
""")
topic("HoldButton", "Bind a ContextActionService hold action and expose an unbind function",
      [(0.1,"quick interaction"),(0.25,"short interaction"),(0.5,"half-second hold"),(1,"one-second hold"),(1.5,"long hold"),(2,"deliberate hold")], """
    local Actions = game:GetService("ContextActionService")
    local Hold = {}
    function Hold.Bind(name, key, callback)
        local generation = 0
        Actions:BindAction(name, function(_, state)
            generation += 1
            local current = generation
            if state == Enum.UserInputState.Begin then
                task.delay($v, function()
                    if generation == current then
                        callback()
                    end
                end)
            end
            return Enum.ContextActionResult.Sink
        end, true, key)
        return function()
            generation += 1
            Actions:UnbindAction(name)
        end
    end
    return Hold
""")
topic("ColorRamp", "Interpolate a ColorSequence between two colors at a configurable number of samples",
      [(2,"simple gradient"),(3,"three-stop gradient"),(4,"four-stop gradient"),(6,"soft gradient"),(12,"fine gradient"),(20,"detailed gradient")], """
    local Ramp = {}
    function Ramp.Sequence(a, b)
        local keys = {}
        for i = 0, $v - 1 do
            local t = i / ($v - 1)
            keys[i + 1] = ColorSequenceKeypoint.new(t, a:Lerp(b, t))
        end
        return ColorSequence.new(keys)
    end
    return Ramp
""")
topic("LoopClock", "Create a fixed-interval clock that accumulates delta time and reports ticks",
      [(0.1,"fast UI clock"),(0.25,"quarter-second clock"),(0.5,"half-second clock"),(1,"second clock"),(2,"ambient clock"),(5,"slow clock")], """
    local Clock = {}
    function Clock.new()
        local carry = 0
        local self = {}
        function self:Step(dt)
            carry += math.max(0, dt)
            local ticks = math.floor(carry / $v)
            carry -= ticks * $v
            return ticks
        end
        return self
    end
    return Clock
""")
topic("WeightedAverage", "Maintain a rolling average over a bounded window of numeric readings",
      [(3,"short sample"),(5,"camera smoothing"),(8,"movement smoothing"),(12,"UI smoothing"),(20,"audio meter"),(60,"long sample")], """
    local Average = {}
    function Average.new()
        local samples, sum, cursor = {}, 0, 1
        local self = {}
        function self:Push(value)
            local old = samples[cursor] or 0
            sum += value - old
            samples[cursor] = value
            cursor = cursor % $v + 1
            return sum / #samples
        end
        return self
    end
    return Average
""")
topic("ModelRotation", "Rotate a Roblox model around its pivot using delta time",
      [(15,"slow display"),(30,"museum exhibit"),(45,"showcase"),(60,"menu preview"),(90,"turntable"),(180,"fast preview")], """
    local Rotation = {}
    function Rotation.Step(model, dt)
        local pivot = model:GetPivot()
        model:PivotTo(pivot * CFrame.Angles(0, math.rad($v) * dt, 0))
    end
    return Rotation
""")
topic("WaypointMotion", "Move a model along a list of Vector3 waypoints at a fixed speed",
      [(2,"slow pet"),(4,"walking display"),(8,"moving cart"),(12,"rail car"),(20,"flying display"),(32,"fast platform")], """
    local Motion = {}
    function Motion.new(points)
        local index = 1
        local self = {}
        function self:Step(model, dt)
            if index > #points then
                return false
            end
            local position = model:GetPivot().Position
            local budget = math.max(0, dt) * $v
            while index <= #points do
                local delta = points[index] - position
                local distance = delta.Magnitude
                if distance <= budget then
                    position = points[index]
                    budget -= distance
                    index += 1
                else
                    position += delta.Unit * budget
                    break
                end
            end
            model:PivotTo(CFrame.new(position) * model:GetPivot().Rotation)
            return index <= #points
        end
        return self
    end
    return Motion
""")
topic("SoundEnvelope", "Fade a Sound to a target volume over a configured duration",
      [(0.2,"UI sound"),(0.5,"short ambience"),(1,"music intro"),(2,"room ambience"),(4,"daytime music"),(8,"long transition")], """
    local TweenService = game:GetService("TweenService")
    local Audio = {}
    function Audio.Fade(sound, volume)
        local tween = TweenService:Create(sound, TweenInfo.new($v), {
            Volume = math.clamp(volume, 0, 10)
        })
        tween:Play()
        return tween
    end
    return Audio
""")
topic("ParticleBurst", "Emit a short burst from a supplied ParticleEmitter without enabling continuous emission",
      [(4,"tiny sparkle"),(8,"small dust"),(16,"leaf puff"),(24,"water splash"),(40,"confetti"),(64,"festival burst")], """
    local Burst = {}
    function Burst.Emit(emitter)
        emitter:Emit($v)
    end
    return Burst
""")
topic("BeamFade", "Create a beam fade tween and return a cleanup callback",
      [(0.1,"brief glint"),(0.25,"short ribbon"),(0.5,"soft trail"),(1,"light stream"),(2,"slow ribbon"),(3,"cinematic stream")], """
    local TweenService = game:GetService("TweenService")
    local BeamFade = {}
    function BeamFade.Play(beam)
        local tween = TweenService:Create(beam, TweenInfo.new($v), {Brightness = 0})
        tween:Play()
        return function()
            tween:Cancel()
        end
    end
    return BeamFade
""")
topic("AnimationPlayback", "Load an animation through an Animator and return its track",
      [(0.5,"slow idle"),(0.75,"gentle gesture"),(1,"normal gesture"),(1.25,"quick gesture"),(1.5,"fast gesture"),(2,"rapid gesture")], """
    local Playback = {}
    function Playback.Play(animator, animation, looped)
        local track = animator:LoadAnimation(animation)
        track.Looped = looped == true
        track:Play(0.15, 1, $v)
        return track
    end
    return Playback
""")
topic("GravityArc", "Sample an analytical gravity arc from an origin and initial velocity",
      [(4,"short fountain"),(8,"small fountain"),(12,"jump preview"),(16,"rain arc"),(24,"long arc"),(32,"cinematic arc")], """
    local Arc = {}
    function Arc.Sample(origin, velocity, duration)
        local points = {}
        local gravity = Vector3.new(0, -workspace.Gravity, 0)
        for i = 0, $v do
            local t = duration * i / $v
            points[i + 1] = origin + velocity*t + gravity*(0.5*t*t)
        end
        return points
    end
    return Arc
""")
topic("ClockLighting", "Convert elapsed seconds into a looping in-game hour",
      [(60,"one-minute day"),(300,"five-minute day"),(600,"ten-minute day"),(1200,"twenty-minute day"),(1800,"half-hour day"),(3600,"hour-long day")], """
    local DayClock = {}
    function DayClock.Hour(elapsed, startHour)
        return ((startHour or 0) + elapsed / $v * 24) % 24
    end
    return DayClock
""")
topic("SpatialBuckets", "Index Vector3 positions into horizontal grid cells and query one cell",
      [(4,"small props"),(8,"garden objects"),(16,"room objects"),(32,"village props"),(64,"large landmarks"),(128,"region markers")], """
    local Buckets = {}
    function Buckets.new()
        local cells = {}
        local function key(position)
            return math.floor(position.X / $v) .. ":" .. math.floor(position.Z / $v)
        end
        local self = {}
        function self:Add(id, position)
            local k = key(position)
            cells[k] = cells[k] or {}
            table.insert(cells[k], id)
        end
        function self:Get(position)
            return table.clone(cells[key(position)] or {})
        end
        return self
    end
    return Buckets
""")
topic("PageWindow", "Return a bounded page of a list and the number of pages",
      [(4,"compact list"),(6,"dialogue list"),(8,"inventory page"),(12,"catalog page"),(20,"large catalog"),(30,"gallery page")], """
    local Pages = {}
    function Pages.Get(items, page)
        local count = math.ceil(#items / $v)
        if count == 0 then
            return {}, 0
        end
        local current = math.clamp(math.floor(page), 1, count)
        local first = (current - 1) * $v + 1
        local result = {}
        for i = first, math.min(first + $v - 1, #items) do
            table.insert(result, items[i])
        end
        return result, count
    end
    return Pages
""")
topic("NoiseOffset", "Generate deterministic smooth 3D noise offsets for a moving decoration",
      [(0.5,"gentle hover"),(1,"floating lantern"),(2,"drifting cloud"),(3,"ambient sculpture"),(5,"large scenery"),(8,"wide drift")], """
    local Drift = {}
    function Drift.Offset(time, seed)
        return Vector3.new(math.noise(time, seed, 0),
            math.noise(0, time, seed), math.noise(seed, 0, time)) * $v
    end
    return Drift
""")
topic("NumberTween", "Interpolate a numeric value over time with smooth easing",
      [(0.1,"instant UI value"),(0.25,"quick counter"),(0.5,"score display"),(1,"loading number"),(2,"stat reveal"),(4,"cinematic count")], """
    local Tween = {}
    function Tween.Value(from, to, elapsed)
        local t = math.clamp(elapsed / $v, 0, 1)
        local eased = t*t*(3 - 2*t)
        return from + (to - from) * eased, t >= 1
    end
    return Tween
""")


PARAMETERS = {
    "SmoothRange": "the upper endpoint, with an optional lower endpoint defaulting to zero",
    "CirclePoints": "the number of points", "SpiralPath": "the number of segments",
    "BezierCurve": "the number of segments", "NumberQueue": "the queue capacity",
    "WeightedPicker": "the exposed DefaultWeight value", "StackInventory": "the maximum stack size",
    "CooldownClock": "the cooldown in seconds", "ProgressBar": "the completion target",
    "GridLayout": "the cell width and height in pixels", "FadePanel": "the fade duration in seconds",
    "HoldButton": "the required hold duration in seconds", "ColorRamp": "the number of color keypoints",
    "LoopClock": "the tick interval in seconds", "WeightedAverage": "the window size",
    "ModelRotation": "the rotation speed in degrees per second", "WaypointMotion": "the speed in studs per second",
    "SoundEnvelope": "the fade duration in seconds", "ParticleBurst": "the emitted particle count",
    "BeamFade": "the fade duration in seconds", "AnimationPlayback": "the playback speed",
    "GravityArc": "the number of segments", "ClockLighting": "the real seconds per game day",
    "SpatialBuckets": "the cell width in studs", "PageWindow": "the page size",
    "NoiseOffset": "the offset amplitude", "NumberTween": "the duration in seconds",
}


def examples():
    for name, task, values, source in TOPICS:
        for index, (value, scenario) in enumerate(values):
            prompt = (f"{task}. Use {value} for {PARAMETERS[name]}. "
                      f"Context: {scenario}. Return a reusable Luau ModuleScript.")
            yield {"id": f"{name}_{index + 1:02d}", "family": name, "prompt": prompt,
                   "code": Template(source).substitute(v=value),
                   "split": "heldout" if index == len(values) - 1 else "train"}
