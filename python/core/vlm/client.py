# -*- coding: utf-8 -*-
"""
VLM 客户端 - AI 页面理解

作者: zhandi1949@gmail.com wx:fhai7890

集成视觉语言模型进行问卷页面分析和理解
"""
import base64
import httpx
import logging
from typing import Any, Dict, Optional

from core.config import settings

logger = logging.getLogger(__name__)


class VLMClient:
    """视觉语言模型 (VLM) API 客户端"""

    def __init__(self, api_key: Optional[str] = None, api_url: Optional[str] = None,
                 model: Optional[str] = None):
        self.api_key = api_key or settings.vlm.api_key
        self.api_url = api_url or settings.vlm.api_url
        self.model = model or settings.vlm.model
        self.timeout = settings.vlm.timeout

    async def analyze_page(self, screenshot: bytes, dom: str,
                          profile_traits: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        使用 VLM 分析页面

        参数:
            screenshot: 页面截图（字节）
            dom: 页面 DOM 结构
            profile_traits: 用于生成答案的用户画像特征

        返回:
            结构化页面分析结果
        """
        if not self.api_key:
            raise ValueError("VLM API 密钥未配置")

        # 将截图编码为 base64
        screenshot_b64 = base64.b64encode(screenshot).decode("utf-8")

        # 构建提示词
        prompt = self._build_page_analysis_prompt(dom, profile_traits)

        # 准备请求
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{screenshot_b64}"
                            }
                        }
                    ]
                }
            ],
            "max_tokens": 2000
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.api_url}/chat/completions",
                    headers=headers,
                    json=payload
                )
                response.raise_for_status()
                result = response.json()

                return self._parse_vlm_response(result)

        except httpx.HTTPError as e:
            logger.error(f"VLM API 错误: {e}")
            raise

    def _build_page_analysis_prompt(self, dom: str,
                                   profile_traits: Optional[Dict[str, Any]] = None) -> str:
        """构建页面分析提示词"""
        traits_context = ""
        if profile_traits:
            traits_context = f"\n用户画像: {profile_traits}"

        return f"""分析这个问卷页面并提取:
1. 所有问题及其类型（单选、多选、文本输入等）
2. 每个问题的所有可用选项
3. 每个可交互元素的选择器/CSS 路径

DOM 结构:
{dom[:5000]}

{traits_context}

请以 JSON 格式返回分析结果。"""

    def _parse_vlm_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """解析 VLM API 响应"""
        try:
            content = response["choices"][0]["message"]["content"]
            import json
            # 尝试从响应中提取 JSON
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]

            return json.loads(content.strip())
        except (KeyError, json.JSONDecodeError) as e:
            logger.error(f"解析 VLM 响应失败: {e}")
            return {"error": "解析响应失败", "raw": response}
