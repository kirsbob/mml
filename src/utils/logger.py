from __future__ import annotations

from loguru import logger


def get_logger(name: str) -> logger:
    """获取logger实例"""
    return logger.bind(module=name)
