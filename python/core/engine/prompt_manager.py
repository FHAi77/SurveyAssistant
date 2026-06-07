# -*- coding: utf-8 -*-
"""
提示词管理器 - 加载和管理 prompts.yaml 模板

提供运行时热重载能力，支持动态注入变量。
"""
import os
import threading
from pathlib import Path
from typing import Any, Dict, Optional

import yaml
from loguru import logger


class PromptManager:
    """提示词管理器（单例）"""

    _instance: Optional["PromptManager"] = None
    _lock = threading.Lock()

    def __init__(self, config_path: Optional[str] = None):
        self._lock_inner = threading.RLock()
        self._prompts: Dict[str, str] = {}
        self._config_path = config_path or self._default_config_path()
        self._last_mtime: float = 0.0
        self._load()

    @classmethod
    def _default_config_path(cls) -> str:
        """获取默认配置文件路径"""
        base = Path(__file__).parent.parent.parent
        return str(base / "config" / "prompts.yaml")

    @classmethod
    def get_instance(cls, config_path: Optional[str] = None) -> "PromptManager":
        """获取单例实例"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls(config_path)
        return cls._instance

    def _load(self) -> None:
        """从 YAML 文件加载提示词"""
        if not os.path.exists(self._config_path):
            logger.warning(f"[PromptManager] 配置文件不存在: {self._config_path}")
            return

        try:
            mtime = os.path.getmtime(self._config_path)
            with open(self._config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            if not data:
                logger.warning("[PromptManager] 配置文件为空")
                return

            with self._lock_inner:
                self._prompts = data
                self._last_mtime = mtime
            logger.info(f"[PromptManager] 已加载 {len(self._prompts)} 个提示词模板")
        except yaml.YAMLError as e:
            logger.error(f"[PromptManager] YAML 解析失败: {e}")
        except Exception as e:
            logger.error(f"[PromptManager] 加载失败: {e}")

    def get(self, key: str, **kwargs: Any) -> str:
        """获取并渲染提示词模板

        Args:
            key: 提示词标识（如 'vision_structure', 'answer_generation'）
            **kwargs: 动态注入的变量（如 now, seed, task_context 等）

        Returns:
            渲染后的提示词字符串
        """
        # 自动热重载
        self._check_reload()

        with self._lock_inner:
            template = self._prompts.get(key, "")

        if not template:
            logger.warning(f"[PromptManager] 未找到提示词模板: {key}")
            return ""

        return self._render(template, **kwargs)

    def _render(self, template: str, **kwargs: Any) -> str:
        """将变量注入模板"""
        for k, v in kwargs.items():
            placeholder = "{" + k + "}"
            value_str = self._to_string(v)
            template = template.replace(placeholder, value_str)
        return template

    def _to_string(self, value: Any) -> str:
        """将任意值转为字符串"""
        if value is None:
            return ""
        if isinstance(value, dict) or isinstance(value, list):
            import json
            return json.dumps(value, ensure_ascii=False)
        return str(value)

    def _check_reload(self) -> None:
        """检查文件是否更新，必要时热重载"""
        try:
            if not os.path.exists(self._config_path):
                return
            mtime = os.path.getmtime(self._config_path)
            if mtime > self._last_mtime:
                logger.info("[PromptManager] 检测到 prompts.yaml 变更，热重载中...")
                self._load()
        except Exception as e:
            logger.debug(f"[PromptManager] 热重载检查失败: {e}")

    def reload(self) -> bool:
        """手动触发重载"""
        try:
            self._load()
            return True
        except Exception as e:
            logger.error(f"[PromptManager] 手动重载失败: {e}")
            return False

    def keys(self) -> list:
        """返回所有可用的提示词 key"""
        with self._lock_inner:
            return list(self._prompts.keys())

    def __contains__(self, key: str) -> bool:
        with self._lock_inner:
            return key in self._prompts

    def __getitem__(self, key: str) -> str:
        with self._lock_inner:
            return self._prompts[key]


# 全局便捷函数
def get_prompt_manager() -> PromptManager:
    return PromptManager.get_instance()


def render_prompt(key: str, **kwargs: Any) -> str:
    """便捷函数：获取并渲染提示词"""
    return get_prompt_manager().get(key, **kwargs)
