"""Provider registry and selection."""

from __future__ import annotations

from typing import Mapping

from .base import LaunchError, Provider, SessionRequest, SessionResult
from .hc import HcProvider
from .herdr import HerdrProvider
from .plain import PlainProvider
from .rex import RexProvider

PROVIDERS: tuple[Provider, ...] = (
    HerdrProvider(),
    RexProvider(),
    HcProvider(),
    PlainProvider(),
)


def provider_names() -> tuple[str, ...]:
    return tuple(provider.name for provider in PROVIDERS)


def get_provider(name: str) -> Provider:
    for provider in PROVIDERS:
        if provider.name == name:
            return provider
    raise LaunchError(f"未知的会话后端：{name}")


def select_provider(requested: str, env: Mapping[str, str], which) -> Provider:
    if requested != "auto":
        return get_provider(requested)
    scored: list[tuple[int, int, Provider]] = []
    for index, provider in enumerate(PROVIDERS):
        priority = provider.detect(env, which)
        if priority is not None:
            scored.append((priority, -index, provider))
    if not scored:
        raise LaunchError("没有检测到可用的会话后端")
    return max(scored, key=lambda item: (item[0], item[1]))[2]


def list_providers() -> list[dict]:
    return [
        {
            "name": provider.name,
            "capabilities": sorted(provider.capabilities),
            "reuse_option": provider.reuse_option,
            "options": {
                key: provider.options[key] for key in sorted(provider.options)
            },
        }
        for provider in PROVIDERS
    ]