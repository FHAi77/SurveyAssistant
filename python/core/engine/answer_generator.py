# -*- coding: utf-8 -*-
"""
答案生成器 - LLM 个性化答案生成

功能：
- 基于画像 + 任务上下文 + 历史答案生成推荐答案
- 支持单选/多选/批量输入/矩阵等题型
"""
import json
import logging
from typing import Any, Dict, List, Optional

from loguru import logger

from core.config import settings
from core.engine.prompt_manager import render_prompt

logger = logging.getLogger(__name__)

# OpenAI 兼容模型列表
_OPENAI_COMPAT_MODELS = frozenset({
    "qwen3.5-flash", "qwen3.5-plus", "qwen3.6-plus",
    "qwen3-max", "qwq-plus", "deepseek-v3.2", "deepseek-chat",
})


class AnswerGenerator:
    """LLM 答案生成器"""

    _BASE_URL_BJ = "https://dashscope.aliyuncs.com/compatible-mode/v1"

    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None,
                 api_url: Optional[str] = None):
        self.model = model or settings.llm.model or "deepseek-v3.2"
        self.api_key = api_key or settings.llm.api_key
        self.api_url = api_url or settings.llm.api_url
        self.timeout = settings.llm.timeout

    async def generate_answers(
        self,
        controls: List[Dict[str, Any]],
        profile_context: str = "",
        basic_info_context: str = "",
        task_context: str = "",
        history_context: str = "",
        seed: str = "",
        now: str = "",
    ) -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """生成推荐答案

        Args:
            controls: 控件列表（来自 VisionAnalyzer）
            profile_context: 用户画像文本
            basic_info_context: 基础信息答案
            task_context: 任务 prompt
            history_context: 历史答案
            seed: 随机种子
            now: 当前时间

        Returns:
            (controls_with_answers, usage_info)
        """
        if not self.api_key:
            logger.warning("[AnswerGenerator] LLM API Key 未配置，跳过答案生成")
            return self._empty_answers(controls), {}

        if not controls:
            return [], {}

        # 构建 prompt
        controls_json = json.dumps(controls, ensure_ascii=False, indent=2)
        prompt = render_prompt(
            "answer_generation",
            now=now,
            seed=seed,
            task_context=task_context,
            basic_info_context=basic_info_context,
            profile_context=profile_context,
            history_context=history_context,
            controls_json=controls_json,
        )

        # 调用 LLM
        try:
            raw_response, usage = await self._call_llm(prompt)
            answers = self._parse_answers(raw_response)

            # 合并答案到控件
            result = self._merge_answers(controls, answers)
            return result, usage

        except Exception as e:
            logger.error(f"[AnswerGenerator] 答案生成失败: {e}")
            return self._empty_answers(controls), {"error": str(e)}

    async def _call_llm(self, prompt: str) -> tuple[str, Dict[str, Any]]:
        """调用 LLM API"""
        import httpx

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 2000,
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

    def _parse_answers(self, raw_response: str) -> Dict[str, Any]:
        """解析 LLM 返回的答案 JSON"""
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
            if isinstance(data, dict) and "answers" in data:
                return {a["control_id"]: a for a in data["answers"]}
        except json.JSONDecodeError:
            logger.warning("[AnswerGenerator] 答案 JSON 解析失败")

        return {}

    def _merge_answers(
        self,
        controls: List[Dict[str, Any]],
        answers: Dict[str, Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """将答案合并到控件列表"""
        result = []
        for ctrl in controls:
            c = dict(ctrl)
            ctrl_id = ctrl.get("control_id", "")
            if ctrl_id in answers:
                ans = answers[ctrl_id]
                c["recommended_answer"] = ans.get("recommended_answer")
                c["recommended_reason"] = ans.get("recommended_reason", "")
            else:
                c["recommended_answer"] = None
                c["recommended_reason"] = ""
            result.append(c)
        return result

    def _empty_answers(self, controls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """生成空答案（未配置 LLM 时）"""
        return [
            dict(c, recommended_answer=None, recommended_reason="LLM 未配置")
            for c in controls
        ]

    @staticmethod
    def format_profile_context(persona: dict) -> str:
        """将画像 dict 格式化为文本"""
        if not persona:
            return "（无画像）"

        lines = []
        for key in [
            "性别", "年龄", "职业", "婚姻状况", "学历",
            "居住地区", "家庭年收入", "家庭平均月收入",
            "是否有孩子", "孩子年龄和性别",
            "偏好/性格特征",
        ]:
            val = persona.get(key)
            if val:
                lines.append(f"  {key}: {val}")

        return "\n".join(lines) if lines else "（画像信息不完整）"

    @staticmethod
    def format_basic_info_context(answers: List[dict]) -> str:
        """将已确认答案格式化为文本"""
        if not answers:
            return "（无基础信息）"

        lines = []
        for ans in answers:
            q = ans.get("question_text", "")
            a = ans.get("answer_text", "")
            if q and a:
                lines.append(f"  {q}: {a}")

        return "\n".join(lines) if lines else "（无基础信息）"

    @staticmethod
    def format_history_context(answers: List[dict]) -> str:
        """将历史答案格式化为文本（同窗口，同问卷）"""
        if not answers:
            return "（无历史答案）"

        lines = []
        for ans in answers[-20:]:  # 只取最近 20 条
            q = ans.get("question_text", "")
            a = ans.get("answer_text", "")
            if q and a:
                lines.append(f"  {q}: {a}")

        return "\n".join(lines) if lines else "（无历史答案）"
