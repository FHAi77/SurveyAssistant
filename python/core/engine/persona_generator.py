# -*- coding: utf-8 -*-
"""
画像生成器 - 从任务约束生成用户画像

功能：
- 基于 task_prompt + 基础信息 + LLM 生成画像 JSON
- 支持配额图片转画像
"""
import json
from datetime import datetime
from typing import Any, Dict, Optional
from loguru import logger

from core.config import settings
from core.engine.prompt_manager import render_prompt


class PersonaGenerator:
    """画像生成器"""

    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None,
                 api_url: Optional[str] = None):
        self.model = model or settings.vlm.model or "deepseek-v3.2"
        self.api_key = api_key or settings.vlm.api_key
        self.api_url = api_url or settings.vlm.api_url
        self.timeout = settings.vlm.timeout

    async def generate_persona(
        self,
        task_prompt: str = "",
        persona_prompt: str = "",
        window_prompt: str = "",
        basic_info_context: str = "",
        seed: str = "",
        now: Optional[str] = None,
    ) -> tuple[Dict[str, Any], Dict[str, Any]]:
        """生成用户画像

        Args:
            task_prompt: 任务约束（用户在任务中填写的画像要求）
            persona_prompt: 画像约束（定义画像生成的范围和规则）
            window_prompt: 窗口级画像要求（优先级最高）
            basic_info_context: 基础信息答案
            seed: 随机种子（保证画像一致性）
            now: 当前时间

        Returns:
            (persona_dict, usage_info)
        """
        if not self.api_key:
            logger.warning("[PersonaGenerator] LLM API Key 未配置，使用默认画像")
            return self._default_persona(), {}

        if now is None:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 构建画像约束：窗口级要求优先级最高，其次是画像约束/任务约束
        parts = []
        if window_prompt and window_prompt.strip():
            parts.append(f"【窗口级画像要求，优先遵循】{window_prompt.strip()}")
        if persona_prompt and persona_prompt.strip():
            parts.append(f"【画像生成范围与规则】{persona_prompt.strip()}")
        if task_prompt and task_prompt.strip():
            parts.append(f"【任务级画像要求】{task_prompt.strip()}")
        persona_constraint = "\n\n".join(parts) if parts else "无额外约束"

        prompt = render_prompt(
            "persona_generation",
            now=now,
            seed=seed,
            task_prompt=persona_constraint,
            basic_info_context=basic_info_context or "无基础信息",
        )

        try:
            raw_response, usage = await self._call_llm(prompt)
            persona = self._parse_persona(raw_response)
            return persona, usage
        except Exception as e:
            logger.error(f"[PersonaGenerator] 画像生成失败: {e}")
            return self._default_persona(), {"error": str(e)}

    async def _call_llm(self, prompt: str) -> tuple[str, Dict[str, Any]]:
        """调用 LLM"""
        import httpx

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 1500,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.api_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            result = response.json()

        content = result["choices"][0]["message"]["content"]
        usage = result.get("usage", {})
        return content, usage

    def _parse_persona(self, raw_response: str) -> Dict[str, Any]:
        """解析 LLM 返回的画像 JSON"""
        text = raw_response.strip()

        # 提取 JSON
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            parts = text.split("```")
            if len(parts) >= 2:
                text = parts[1]
        text = text.strip()

        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            logger.warning("[PersonaGenerator] 画像 JSON 解析失败")

        return self._default_persona()

    def _default_persona(self) -> Dict[str, Any]:
        """返回默认画像"""
        return {
            "性别": "女",
            "年龄": 30,
            "职业": "公司职员",
            "婚姻状况": "未婚",
            "学历": "本科",
            "居住地区": "北京",
            "家庭年收入": "15-25万",
            "家庭平均月收入": "1.5-2万",
            "偏好/性格特征": "理性消费，注重生活品质",
        }

    @staticmethod
    def format_for_answer_prompt(persona: Dict[str, Any]) -> str:
        """将画像格式化为答案生成 prompt 的上下文"""
        if not persona:
            return "（无画像）"

        lines = []
        for key, val in persona.items():
            if val is not None and val != "":
                lines.append(f"  {key}: {val}")

        return "\n".join(lines) if lines else "（画像信息不完整）"
