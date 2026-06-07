# -*- coding: utf-8 -*-
"""
视觉分析器 - VLM 页面结构识别

功能：
- 调用 VLM 分析问卷页面截图
- 支持 MD5 缓存，避免重复调用
- 返回控件列表 + 归一化坐标 [0,1000]
"""
import base64
import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from core.engine.prompt_manager import render_prompt
from core.engine.screenshot_processor import capture_and_process_screenshot
from core.vlm.client import VLMClient

logger = logging.getLogger(__name__)

# 全局内存缓存
_memory_cache: Dict[str, Dict[str, Any]] = {}
_cache_stats = {"hit": 0, "miss": 0}


class VisionAnalyzer:
    """视觉页面结构分析器"""

    def __init__(
        self,
        vlm_client: Optional[VLMClient] = None,
        cache_dir: Optional[Path] = None,
        enable_cache: bool = True,
    ):
        self.vlm = vlm_client or VLMClient()
        self.cache_dir = cache_dir
        self.enable_cache = enable_cache
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    async def analyze_page(
        self,
        page,
        task_id: int = 0,
        profile_id: str = "",
        screenshot_result: Optional[Dict[str, Any]] = None,
        task_prompt: str = "",
    ) -> Dict[str, Any]:
        """分析页面结构

        Args:
            page: Playwright Page 对象
            task_id: 任务 ID（用于缓存）
            profile_id: Profile ID（用于缓存）
            screenshot_result: 可选，已有的截图结果（避免重复截图）
            task_prompt: 任务上下文提示词

        Returns:
            VLM 页面结构分析结果，包含 controls / page_text / next_button_bbox 等
        """
        # 截图
        if screenshot_result is None:
            screenshot_result = await capture_and_process_screenshot(
                page, task_id=task_id, profile_id=profile_id,
            )
            if not screenshot_result.get("ok"):
                return {"error": screenshot_result.get("error", "截图失败"), "controls": []}

        img_b64 = screenshot_result["img_b64"]
        md5 = screenshot_result["screenshot_md5"]
        cache_key = f"{task_id}_{profile_id}_{md5}"

        # 检查缓存
        cached = self._get_from_cache(cache_key)
        if cached is not None:
            _cache_stats["hit"] += 1
            logger.info(f"[VisionAnalyzer] 缓存命中 ({cache_key}), hit rate={_cache_stats['hit']/(_cache_stats['hit']+_cache_stats['miss']+1):.2%}")
            cached["from_cache"] = True
            return cached

        _cache_stats["miss"] += 1

        # 调用 VLM
        raw_controls, usage = await self._call_vision_api(
            img_b64=img_b64,
            task_prompt=task_prompt,
        )

        result = {
            "controls": raw_controls or [],
            "page_text": "",
            "next_button_bbox": None,
            "next_button_text": "",
            "has_next": True,
            "from_cache": False,
            "screenshot_md5": md5,
            "usage": usage,
        }

        # 填充元信息
        if raw_controls:
            # 取第一个控件的 page_text
            for ctrl in raw_controls:
                if ctrl.get("page_text"):
                    result["page_text"] = ctrl["page_text"]
                    break
            # 推进按钮信息
            for ctrl in raw_controls:
                if "next_button_bbox" in ctrl:
                    result["next_button_bbox"] = ctrl.get("next_button_bbox")
                    result["next_button_text"] = ctrl.get("next_button_text", "")
                    result["has_next"] = ctrl.get("has_next", True)
                    break

        # 写入缓存
        self._save_to_cache(cache_key, result)

        return result

    async def _call_vision_api(
        self,
        img_b64: str,
        task_prompt: str = "",
    ) -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """调用 VLM API"""
        # 构建 prompt
        prompt = render_prompt(
            "vision_structure",
            task_prompt=task_prompt or "请仔细分析问卷页面，识别所有控件和题目。",
        )

        # 准备请求
        headers = {
            "Authorization": f"Bearer {self.vlm.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.vlm.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"},
                        },
                    ],
                }
            ],
            "max_tokens": 2500,
        }

        try:
            import httpx
            async with httpx.AsyncClient(timeout=self.vlm.timeout) as client:
                response = await client.post(
                    f"{self.vlm.api_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                result = response.json()

            content = result["choices"][0]["message"]["content"]
            usage = result.get("usage", {})

            # 解析 JSON
            parsed = self._parse_json_response(content)
            return parsed, usage

        except Exception as e:
            logger.error(f"[VisionAnalyzer] VLM 调用失败: {e}")
            return [], {"error": str(e)}

    def _parse_json_response(self, content: str) -> List[Dict[str, Any]]:
        """解析 VLM 返回的 JSON 响应"""
        text = content.strip()

        # 提取 JSON（去掉 markdown 代码块）
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            parts = text.split("```")
            if len(parts) >= 2:
                text = parts[1]
            else:
                text = text.strip("`")

        text = text.strip()

        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            # 尝试修复 JSON
            try:
                repaired = render_prompt("json_repair", bad_text=text)
                data = json.loads(repaired)
            except Exception as e:
                logger.error(f"[VisionAnalyzer] JSON 解析和修复均失败: {e}")
                return []

        # 支持直接返回 dict 或包装在 structure/data 等字段下
        if isinstance(data, dict):
            if "controls" in data:
                return data["controls"]
            # 直接返回顶层字段
            return [data] if data.get("controls") or data.get("next_button_bbox") else []

        if isinstance(data, list):
            return data

        return []

    def _get_from_cache(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """从内存缓存获取"""
        if not self.enable_cache:
            return None
        return _memory_cache.get(cache_key)

    def _save_to_cache(self, cache_key: str, result: Dict[str, Any]) -> None:
        """保存到缓存"""
        if not self.enable_cache:
            return
        _memory_cache[cache_key] = dict(result, from_cache=False)

        # 写入磁盘
        if self.cache_dir:
            try:
                cache_file = self.cache_dir / f"{cache_key}.json"
                # 只缓存结构信息，不缓存图片
                disk_result = {k: v for k, v in result.items() if k != "img_b64"}
                cache_file.write_text(json.dumps(disk_result, ensure_ascii=False), encoding="utf-8")
            except Exception as e:
                logger.debug(f"[VisionAnalyzer] 缓存写入失败: {e}")

    @staticmethod
    def invalidate_cache(task_id: int, profile_id: str, md5: str = "") -> int:
        """清除指定任务的缓存"""
        prefix = f"{task_id}_{profile_id}_"
        removed = 0
        for key in list(_memory_cache.keys()):
            if key.startswith(prefix):
                del _memory_cache[key]
                removed += 1
        logger.info(f"[VisionAnalyzer] 已清除 {removed} 条缓存 (task={task_id}, profile={profile_id})")
        return removed

    @staticmethod
    def get_cache_stats() -> Dict[str, int]:
        return dict(_cache_stats)
