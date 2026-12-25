"""Seed original local Luau examples. Repeated runs do not duplicate unchanged seeds."""
from pathlib import Path
from learn_web import learn_from_text

SEEDS = {
    'module': '''# Typed module constructor
Create a table with an explicit configuration and constructor.
```luau
--!strict
local Service = {}
Service.__index = Service
export type Config = { enabled: boolean }
function Service.new(config: Config)
    return setmetatable({ config = config }, Service)
end
return Service
```
''',
    'tween': '''# Tween a part
Return the playing tween so its caller can manage its lifetime.
```luau
local TweenService = game:GetService("TweenService")
local function fade(part: BasePart, transparency: number)
    local tween = TweenService:Create(part, TweenInfo.new(0.35), { Transparency = transparency })
    tween:Play()
    return tween
end
return fade
```
''',
    'cleanup': '''# Connection cleanup
Provide a cleanup function for stored connections.
```luau
local function cleanup(connections: { RBXScriptConnection })
    for _, connection in connections do
        connection:Disconnect()
    end
    table.clear(connections)
end
return cleanup
```
''',
}


def seed_builtin_lessons():
    return [learn_from_text(text, 'local://nova-seed/' + name, 'local-authored')
            for name, text in SEEDS.items()]


if __name__ == '__main__':
    print(seed_builtin_lessons())
