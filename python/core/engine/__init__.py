# -*- coding: utf-8 -*-
"""
核心自动化引擎模块

包含以下子模块：
- prompt_manager: 提示词模板加载和渲染
- screenshot_processor: 页面截图服务
- intermediate_page_detector: 页面稳定性检测
- vision_analyzer: VLM 页面结构识别
- coordinate_transformer: 坐标转换 [0,1000] → CSS 像素
- coordinate_corrector: DOM 精确坐标修正
- answer_generator: LLM 个性化答案生成
- persona_generator: 画像生成
- human_verification_detector: 人机验证检测
- automation_controller: 自动化执行器
- survey_engine: 主循环调度器
- window_manager: 多窗口线程管理
- human_intervention_manager: 人工介入管理
"""
from core.engine.prompt_manager import PromptManager, get_prompt_manager, render_prompt

__all__ = [
    # prompt_manager
    "PromptManager",
    "get_prompt_manager",
    "render_prompt",
]


def __getattr__(name: str):
    """懒加载其余引擎类，避免循环导入"""
    lazy_imports = {
        "ScreenshotProcessor": "core.engine.screenshot_processor",
        "capture_and_process_screenshot": "core.engine.screenshot_processor",
        "IntermediatePageDetector": "core.engine.intermediate_page_detector",
        "PageState": "core.engine.intermediate_page_detector",
        "DetectionResult": "core.engine.intermediate_page_detector",
        "VisionAnalyzer": "core.engine.vision_analyzer",
        "CoordinateTransformer": "core.engine.coordinate_transformer",
        "HumanVerificationDetector": "core.engine.human_verification_detector",
        "dispatch_bbox_correction": "core.engine.coordinate_corrector",
        "AnswerGenerator": "core.engine.answer_generator",
        "PersonaGenerator": "core.engine.persona_generator",
        "AutomationConfig": "core.engine.automation_controller",
        "AutomationController": "core.engine.automation_controller",
        "SurveyEngine": "core.engine.survey_engine",
        "SurveyEngineThread": "core.engine.survey_engine",
        "EngineConfig": "core.engine.survey_engine",
        "WindowManager": "core.engine.window_manager",
        "get_window_manager": "core.engine.window_manager",
        "HumanInterventionManager": "core.engine.human_intervention_manager",
    }
    if name in lazy_imports:
        import importlib
        module = importlib.import_module(lazy_imports[name])
        obj = getattr(module, name)
        globals()[name] = obj
        __all__.append(name)
        return obj
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
