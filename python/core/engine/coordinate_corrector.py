# -*- coding: utf-8 -*-
"""
DOM 坐标修正器 - 通过 DOM 查找精确修正控件坐标

支持框架：Vue、Bootstrap、React、原生 HTML
处理题型：单选、多选、矩阵、批量文本输入、下拉框

核心策略：
- 有控件（has_control=radio/checkbox）：通过 DOM 锚点定位真实可点击区域
- 无控件（has_control=none）：扩展 bbox 到文字区域水平中央
- 视觉可见性：只处理 display≠none, visibility≠hidden, opacity>0 的元素
"""
import logging
from typing import Any, Dict, List, Optional

from loguru import logger

logger = logging.getLogger(__name__)

# 已知的 has_control 值
_VALID_HAS_CONTROL = frozenset({"none", "checkbox", "radio", "icon", "text_input"})


def _is_visible(element_info: Dict[str, Any]) -> bool:
    """判断元素是否视觉可见"""
    if element_info.get("display") == "none":
        return False
    if element_info.get("visibility") in ("hidden", "collapse"):
        return False
    opacity = element_info.get("opacity", 1.0)
    try:
        if float(opacity) <= 0:
            return False
    except (ValueError, TypeError):
        pass
    return True


def _norm_bbox(bbox: List[float]) -> List[float]:
    """确保 bbox 格式为 [x1, y1, x2, y2]"""
    if not bbox or len(bbox) < 4:
        return bbox
    x1, y1, x2, y2 = bbox[0], bbox[1], bbox[2], bbox[3]
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    return [x1, y1, x2, y2]


def _bbox_center(bbox: List[float]) -> tuple[float, float]:
    """获取 bbox 中心点"""
    return (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2


def _bbox_width(bbox: List[float]) -> float:
    return abs(bbox[2] - bbox[0])


async def apply_bbox_correction(
    controls: List[Dict[str, Any]],
    page,
    original_width: int = 0,
    original_height: int = 0,
    device_pixel_ratio: float = 1.0,
) -> List[Dict[str, Any]]:
    """统一调度所有题型的 DOM 坐标修正

    Args:
        controls: VLM 原始控件列表（归一化 [0,1000]）
        page: Playwright Page 对象
        original_width: 原图宽度（像素）
        original_height: 原图高度（像素）
        device_pixel_ratio: 设备像素比

    Returns:
        修正后的控件列表
    """
    if not controls:
        return controls

    ow = original_width or 1000
    oh = original_height or 1000
    dpr = device_pixel_ratio or 1.0

    # 先按题型分类，再逐个修正
    for ctrl in controls:
        kind = ctrl.get("kind", "")

        if kind in ("single_choice", "multi_choice"):
            await _correct_list_choice(ctrl, page, ow, oh, dpr)

        elif kind in ("single_choice_matrix", "multi_choice_matrix", "rating_matrix"):
            await _correct_matrix(ctrl, page, ow, oh, dpr)

        elif kind in ("batch_text_input", "batch_textarea"):
            await _correct_batch_text(ctrl, page, ow, oh, dpr)

        elif kind in ("dropdown",):
            await _correct_dropdown(ctrl, page, ow, oh, dpr)

        elif kind in ("text_input", "textarea"):
            await _correct_text_input(ctrl, page, ow, oh, dpr)

    return controls


# ──────────────────────────────────────────────────────────────────────────────
# 列表题（单选/多选）修正
# ──────────────────────────────────────────────────────────────────────────────

async def _correct_list_choice(
    ctrl: Dict[str, Any],
    page,
    ow: int,
    oh: int,
    dpr: float,
) -> None:
    """修正列表题（单选/多选）的选项坐标"""
    kind = ctrl.get("kind", "")
    question_text = ctrl.get("question_text", "")
    options = ctrl.get("options", [])
    if not options:
        return

    # 判断是否至少有一个选项有控件
    has_any_control = any(
        _get_has_control(opt) in ("checkbox", "radio", "icon")
        for opt in options
    )

    if has_any_control:
        await _correct_list_with_controls(ctrl, page, ow, oh, dpr)
    else:
        _correct_list_without_controls(ctrl, ow, oh, dpr)


def _get_has_control(opt: Dict[str, Any]) -> str:
    v = opt.get("has_control", "none")
    if v in _VALID_HAS_CONTROL:
        return v
    return "none"


async def _correct_list_with_controls(
    ctrl: Dict[str, Any],
    page,
    ow: int,
    oh: int,
    dpr: float,
) -> None:
    """修正有控件的列表题"""
    options = ctrl.get("options", [])
    question_text = ctrl.get("question_text", "")

    # 在页面中查找匹配的选项元素
    candidates = await _find_option_elements(page, question_text, options)
    if not candidates:
        logger.debug(f"[Corrector] 未找到选项 DOM 元素: {question_text[:30]}")
        return

    # 建立 label → DOM bbox 映射
    label_to_dom = {}
    for c in candidates:
        label = c.get("label", "").strip()
        if label:
            label_to_dom[label] = c

    # 修正每个选项的 bbox
    corrected = 0
    for opt in options:
        label = opt.get("label", "").strip()
        if label in label_to_dom:
            dom = label_to_dom[label]
            if dom.get("bbox"):
                opt["bbox"] = _to_normalized(dom["bbox"], ow, oh, dpr)
                corrected += 1

    if corrected > 0:
        logger.debug(f"[Corrector] 列表题修正 {corrected}/{len(options)} 个选项")


async def _find_option_elements(
    page,
    question_text: str,
    options: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """在 DOM 中查找匹配的选项元素

    支持的 DOM 结构：
    - Vue: [data-v-xxx] 属性的元素
    - React: [data-reactroot] 或特定 class
    - Bootstrap: .form-check, .form-check-input
    - 原生: input[type=radio], input[type=checkbox] + label
    """
    try:
        # 提取题干关键词（用于精确定位）
        question_kw = question_text[:20] if question_text else ""

        result = await page.evaluate("""async (qKw, optionLabels) => {
            const results = [];
            const qLower = qKw.toLowerCase();

            // 查找包含题干的区域
            let questionArea = null;
            const allTextEls = document.querySelectorAll('div, span, p, li, label');
            for (const el of allTextEls) {
                const text = (el.innerText || el.textContent || '').substring(0, 50).toLowerCase();
                if (qLower && text.includes(qLower.substring(0, 10))) {
                    questionArea = el;
                    break;
                }
            }

            // 如果没找到题干区域，从 document.body 开始
            const root = questionArea ? questionArea.closest('[data-v-], [data-reactroot], .survey-form, .question, .form-group, form, body') || document.body : document.body;

            // 查找选项元素（多种模式）
            const seen = new Set();
            const labels = Array.isArray(optionLabels) ? optionLabels : [];

            // 模式1: Bootstrap .form-check
            const bootstrapEls = root.querySelectorAll('.form-check-label, .form-check, .custom-control-label');
            for (const label of bootstrapEls) {
                const text = (label.innerText || label.textContent || '').trim();
                if (text && !seen.has(text)) {
                    seen.add(text);
                    const rect = _getVisibleRect(label);
                    if (rect) results.push({ label: text, bbox: rect });
                }
            }

            // 模式2: 原生 input + label
            const inputs = root.querySelectorAll('input[type="radio"], input[type="checkbox"]');
            for (const inp of inputs) {
                const label = inp.closest('label') || document.querySelector(`label[for="${inp.id}"]`);
                const text = label ? (label.innerText || label.textContent || '').trim() : '';
                const key = text || inp.name || inp.id;
                if (!seen.has(key)) {
                    seen.add(key);
                    // 优先取 label 的 rect，其次 input
                    const rect = label ? _getVisibleRect(label) : _getVisibleRect(inp);
                    if (rect) results.push({ label: text, bbox: rect });
                }
            }

            // 模式3: 通用 div/span 选项（Vue/React 常用）
            const optionPatterns = [
                '[class*="option"]', '[class*="choice"]', '[class*="item"]',
                '[class*="radio"]', '[class*="checkbox"]',
            ];
            for (const pat of optionPatterns) {
                const els = root.querySelectorAll(pat);
                for (const el of els) {
                    const text = (el.innerText || el.textContent || '').trim().substring(0, 50);
                    if (text && !seen.has(text) && text.length > 1) {
                        // 检查是否为可见选项（非标题）
                        const rect = _getVisibleRect(el);
                        if (rect && rect[2] - rect[0] > 10 && rect[3] - rect[1] > 10) {
                            seen.add(text);
                            results.push({ label: text, bbox: rect });
                        }
                    }
                }
            }

            // 模式4: 按 label 文本匹配（通用兜底）
            for (const optLabel of labels) {
                const label = String(optLabel || '').trim().substring(0, 30);
                if (!label || seen.has(label)) continue;
                const els = root.querySelectorAll(`*:not(script):not(style)`);
                for (const el of els) {
                    const text = (el.innerText || el.textContent || '').trim().substring(0, 50);
                    if (text === label || text.startsWith(label) || label.startsWith(text)) {
                        const rect = _getVisibleRect(el);
                        if (rect) {
                            seen.add(label);
                            results.push({ label, bbox: rect });
                            break;
                        }
                    }
                }
            }

            return results;

            function _getVisibleRect(el) {
                if (!el) return null;
                const rect = el.getBoundingClientRect();
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) <= 0) return null;
                if (rect.width < 3 || rect.height < 3) return null;
                // 返回 CSS 逻辑像素（Playwright 使用）
                return [
                    rect.left / window.devicePixelRatio,
                    rect.top / window.devicePixelRatio,
                    rect.right / window.devicePixelRatio,
                    rect.bottom / window.devicePixelRatio,
                ];
            }
        }""", question_kw, [opt.get("label", "") for opt in options[:20]])

        # 过滤不可见元素
        filtered = []
        for item in result:
            if item.get("bbox") and len(item["bbox"]) >= 4:
                bbox = item["bbox"]
                if bbox[2] - bbox[0] > 3 and bbox[3] - bbox[1] > 3:
                    filtered.append(item)

        return filtered

    except Exception as e:
        logger.debug(f"[Corrector] _find_option_elements 失败: {e}")
        return []


def _correct_list_without_controls(
    ctrl: Dict[str, Any],
    ow: int,
    oh: int,
    dpr: float,
) -> None:
    """修正无控件的列表题：扩展 bbox 到文字区域"""
    options = ctrl.get("options", [])
    for opt in options:
        bbox = opt.get("bbox", [])
        if not bbox or len(bbox) < 4:
            continue
        bbox = _norm_bbox(bbox)
        # 扩展宽度到文字区域（这里已提供 bbox，只需确保格式正确）
        opt["bbox"] = _to_normalized(bbox, ow, oh, dpr)


# ──────────────────────────────────────────────────────────────────────────────
# 矩阵题修正
# ──────────────────────────────────────────────────────────────────────────────

async def _correct_matrix(
    ctrl: Dict[str, Any],
    page,
    ow: int,
    oh: int,
    dpr: float,
) -> None:
    """修正矩阵题的选项坐标"""
    kind = ctrl.get("kind", "")
    question_text = ctrl.get("question_text", "")
    options = ctrl.get("options", [])
    if not options:
        return

    # 在 DOM 中查找矩阵单元格内的控件
    try:
        row_label = question_text[:30] if question_text else ""
        option_labels = [opt.get("label", "") for opt in options]

        cells = await page.evaluate("""async (rowLabel, optLabels) => {
            const results = [];
            const rowLower = (rowLabel || '').toLowerCase();

            // 查找矩阵行
            let matrixRow = null;
            if (rowLower) {
                const allEls = document.querySelectorAll('tr, .row, [class*="matrix-row"], [class*="matrix-tr"]');
                for (const el of allEls) {
                    const text = (el.innerText || el.textContent || '').substring(0, 50).toLowerCase();
                    if (text.includes(rowLower.substring(0, 8))) {
                        matrixRow = el;
                        break;
                    }
                }
            }

            const searchRoot = matrixRow || document.body;

            // 查找单元格内的控件（radio / checkbox）
            const inputs = searchRoot.querySelectorAll(
                'input[type="radio"], input[type="checkbox"]'
            );

            for (const inp of inputs) {
                // 找列标签
                const cell = inp.closest('td, [class*="cell"], [class*="col"]');
                let colLabel = '';
                if (cell) {
                    // 尝试从表头找列名
                    const headerRow = cell.closest('table')?.querySelector('thead tr, .matrix-header');
                    if (headerRow) {
                        const cells2 = headerRow.querySelectorAll('th, td');
                        const cellIndex = Array.from(cell.parentElement?.children || []).indexOf(cell);
                        if (cells2[cellIndex]) {
                            colLabel = (cells2[cellIndex].innerText || cells2[cellIndex].textContent || '').trim().substring(0, 20);
                        }
                    }
                    if (!colLabel) {
                        colLabel = (cell.innerText || cell.textContent || '').trim().substring(0, 20);
                    }
                }

                const rect = inp.getBoundingClientRect();
                const style = window.getComputedStyle(inp);
                if (style.display === 'none' || parseFloat(style.opacity) <= 0) continue;
                if (rect.width < 2 || rect.height < 2) continue;

                const dpr = window.devicePixelRatio || 1;
                results.push({
                    label: colLabel,
                    bbox: [rect.left / dpr, rect.top / dpr, rect.right / dpr, rect.bottom / dpr],
                });
            }

            // Bootstrap 自定义控件
            const customRadios = searchRoot.querySelectorAll(
                '[class*="custom-control-input"], [class*="form-check-input"]'
            );
            for (const inp of customRadios) {
                const label = inp.closest('.custom-control-label, .form-check-label');
                const text = label ? (label.innerText || label.textContent || '').trim().substring(0, 20) : '';
                const rect = inp.getBoundingClientRect();
                if (rect.width < 2) continue;
                const dpr = window.devicePixelRatio || 1;
                results.push({
                    label: text,
                    bbox: [rect.left / dpr, rect.top / dpr, rect.right / dpr, rect.bottom / dpr],
                });
            }

            return results;
        }""", row_label, option_labels)

        # 建立 label → DOM bbox 映射
        label_to_dom = {}
        for c in cells:
            label = c.get("label", "").strip()
            if label:
                label_to_dom[label] = c

        corrected = 0
        for opt in options:
            label = opt.get("label", "").strip()
            if label in label_to_dom:
                dom = label_to_dom[label]
                if dom.get("bbox"):
                    opt["bbox"] = _to_normalized(dom["bbox"], ow, oh, dpr)
                    corrected += 1

        if corrected > 0:
            logger.debug(f"[Corrector] 矩阵题修正 {corrected}/{len(options)} 个选项: {question_text[:20]}")

    except Exception as e:
        logger.debug(f"[Corrector] 矩阵题 DOM 查找失败: {e}")


# ──────────────────────────────────────────────────────────────────────────────
# 批量文本输入修正
# ──────────────────────────────────────────────────────────────────────────────

async def _correct_batch_text(
    ctrl: Dict[str, Any],
    page,
    ow: int,
    oh: int,
    dpr: float,
) -> None:
    """修正批量文本输入框的坐标"""
    options = ctrl.get("options", [])
    question_text = ctrl.get("question_text", "")

    try:
        inputs = await page.evaluate("""async (qText) => {
            const results = [];
            const qLower = (qText || '').toLowerCase();

            // 查找表单容器
            let formArea = null;
            if (qLower) {
                const allEls = document.querySelectorAll('[class*="question"], [class*="form-group"], [class*="input-group"], form');
                for (const el of allEls) {
                    const text = (el.innerText || el.textContent || '').substring(0, 50).toLowerCase();
                    if (text.includes(qLower.substring(0, 8))) {
                        formArea = el;
                        break;
                    }
                }
            }

            const root = formArea || document.body;

            // 查找所有输入框
            const inputSelectors = [
                'input[type="text"]', 'input:not([type])', 'textarea',
                '[contenteditable="true"]', '[class*="input-field"]',
                '[class*="text-input"]', '[class*="survey-input"]',
            ];

            const seen = new Set();
            for (const sel of inputSelectors) {
                const els = root.querySelectorAll(sel);
                for (const el of els) {
                    if (el.disabled || el.readOnly) continue;
                    const style = window.getComputedStyle(el);
                    if (style.display === 'none' || style.visibility === 'hidden') continue;
                    const rect = el.getBoundingClientRect();
                    if (rect.width < 20 || rect.height < 10) continue;

                    // 取 label
                    let label = '';
                    const id = el.id;
                    if (id) {
                        const lbl = document.querySelector(`label[for="${id}"]`);
                        if (lbl) label = (lbl.innerText || lbl.textContent || '').trim();
                    }
                    if (!label) {
                        const parent = el.closest('[class*="label"], [class*="field"]');
                        if (parent) label = (parent.innerText || '').split('\n')[0].trim().substring(0, 20);
                    }
                    if (!label) label = '';

                    const key = `${rect.left.toFixed(0)}_${rect.top.toFixed(0)}`;
                    if (seen.has(key)) continue;
                    seen.add(key);

                    const dpr = window.devicePixelRatio || 1;
                    results.push({
                        label,
                        bbox: [rect.left / dpr, rect.top / dpr, rect.right / dpr, rect.bottom / dpr],
                    });
                }
            }

            return results;
        }""", question_text[:30])

        # 按 y 坐标排序（从上到下）
        inputs.sort(key=lambda x: x.get("bbox", [0, 0])[1])

        # 分配给选项
        for i in range(len(options)):
            if i < len(inputs):
                dom = inputs[i]
                if dom.get("bbox"):
                    options[i]["bbox"] = _to_normalized(dom["bbox"], ow, oh, dpr)
                    if dom.get("label") and not options[i].get("label"):
                        options[i]["label"] = dom["label"]

        logger.debug(f"[Corrector] 批量文本修正 {len(inputs)} 个输入框")

    except Exception as e:
        logger.debug(f"[Corrector] 批量文本 DOM 查找失败: {e}")


# ──────────────────────────────────────────────────────────────────────────────
# 下拉框修正
# ──────────────────────────────────────────────────────────────────────────────

async def _correct_dropdown(
    ctrl: Dict[str, Any],
    page,
    ow: int,
    oh: int,
    dpr: float,
) -> None:
    """修正下拉框坐标"""
    question_text = ctrl.get("question_text", "")

    try:
        result = await page.evaluate("""async (qText) => {
            const qLower = (qText || '').toLowerCase();
            const selects = document.querySelectorAll('select');
            let target = null;

            for (const sel of selects) {
                const label = sel.closest('.form-group, .form-check, [class*="question"]');
                const text = label ? (label.innerText || '').toLowerCase() : '';
                if (qLower && text.includes(qLower.substring(0, 8))) {
                    target = sel;
                    break;
                }
                if (!target) target = sel;
            }

            if (!target) return null;

            const rect = target.getBoundingClientRect();
            const style = window.getComputedStyle(target);
            if (style.display === 'none') return null;
            const dpr = window.devicePixelRatio || 1;
            return {
                bbox: [rect.left / dpr, rect.top / dpr, rect.right / dpr, rect.bottom / dpr],
            };
        }""", question_text[:30])

        if result and result.get("bbox"):
            ctrl["bbox"] = _to_normalized(result["bbox"], ow, oh, dpr)

    except Exception as e:
        logger.debug(f"[Corrector] 下拉框 DOM 查找失败: {e}")


# ──────────────────────────────────────────────────────────────────────────────
# 文本输入修正
# ──────────────────────────────────────────────────────────────────────────────

async def _correct_text_input(
    ctrl: Dict[str, Any],
    page,
    ow: int,
    oh: int,
    dpr: float,
) -> None:
    """修正文本输入框坐标"""
    question_text = ctrl.get("question_text", "")

    try:
        result = await page.evaluate("""async (qText) => {
            const qLower = (qText || '').toLowerCase();
            const inputs = document.querySelectorAll('input[type="text"], input:not([type]), textarea, [contenteditable="true"]');

            for (const inp of inputs) {
                const parent = inp.closest('[class*="question"], [class*="form-group"], [class*="field"], .form-item');
                const text = parent ? (parent.innerText || '').toLowerCase() : '';
                if (qLower && text.includes(qLower.substring(0, 8))) {
                    const style = window.getComputedStyle(inp);
                    if (style.display === 'none' || style.visibility === 'hidden') continue;
                    const rect = inp.getBoundingClientRect();
                    if (rect.width < 20) continue;
                    const dpr = window.devicePixelRatio || 1;
                    return {
                        bbox: [rect.left / dpr, rect.top / dpr, rect.right / dpr, rect.bottom / dpr],
                    };
                }
            }
            return null;
        }""", question_text[:30])

        if result and result.get("bbox"):
            ctrl["bbox"] = _to_normalized(result["bbox"], ow, oh, dpr)

    except Exception as e:
        logger.debug(f"[Corrector] 文本输入 DOM 查找失败: {e}")


# ──────────────────────────────────────────────────────────────────────────────
# 工具函数
# ──────────────────────────────────────────────────────────────────────────────

def _to_normalized(bbox: List[float], ow: int, oh: int, dpr: float) -> List[float]:
    """将 CSS 逻辑像素转换为归一化 [0,1000]"""
    if not bbox or len(bbox) < 4:
        return bbox
    x1, y1, x2, y2 = bbox[0], bbox[1], bbox[2], bbox[3]
    # CSS 逻辑像素 → 物理像素
    px1, py1 = x1 * dpr, y1 * dpr
    px2, py2 = x2 * dpr, y2 * dpr
    # 物理像素 → 归一化 [0,1000]
    nx1 = px1 * 1000 / ow
    ny1 = py1 * 1000 / oh
    nx2 = px2 * 1000 / ow
    ny2 = py2 * 1000 / oh
    return [round(nx1, 2), round(ny1, 2), round(nx2, 2), round(ny2, 2)]


async def dispatch_bbox_correction(
    controls: List[Dict[str, Any]],
    page,
    screenshot_result: dict,
    enable: bool = True,
) -> List[Dict[str, Any]]:
    """统一调度入口（兼容旧接口）"""
    if not enable:
        return controls

    return await apply_bbox_correction(
        controls,
        page,
        original_width=screenshot_result.get("original_width", 1000),
        original_height=screenshot_result.get("original_height", 1000),
        device_pixel_ratio=screenshot_result.get("device_pixel_ratio", 1.0),
    )
