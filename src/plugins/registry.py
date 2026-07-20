from __future__ import annotations

from typing import Any

from src.plugins.base import Plugin


class PluginRegistry:
    def __init__(self) -> None:
        self._plugins: dict[str, Plugin] = {}

    def register(self, name: str, plugin: Plugin) -> None:
        self._plugins[name] = plugin

    def unregister(self, name: str) -> None:
        self._plugins.pop(name, None)

    def get(self, name: str) -> Plugin | None:
        return self._plugins.get(name)

    def list(self) -> dict[str, Plugin]:
        return self._plugins.copy()

    async def initialize_all(self) -> None:
        for name, plugin in self._plugins.items():
            await plugin.initialize()

    async def health_all(self) -> dict[str, Any]:
        results = {}
        for name, plugin in self._plugins.items():
            results[name] = await plugin.health()
        return results

    async def close_all(self) -> None:
        for name, plugin in self._plugins.items():
            await plugin.close()


_registry: PluginRegistry | None = None


def get_plugin_registry() -> PluginRegistry:
    global _registry
    if _registry is None:
        _registry = PluginRegistry()
    return _registry
