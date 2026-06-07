# -*- coding: utf-8 -*-
"""
坐标转换器 - 归一化 [0,1000] → CSS 逻辑像素

转换流程：
  VLM 归一化坐标 [0, 1000]
    ↓  × (scaled_width / 1000)
  缩略图物理像素
    ↓  ÷ scale_ratio（反算）
  原图物理像素
    ↓  ÷ devicePixelRatio
  CSS 逻辑像素（Playwright 绝对坐标）
"""
import math
from typing import Any, Dict, List, Optional, Tuple


class CoordinateTransformer:
    """坐标转换器"""

    def __init__(
        self,
        original_width: int,
        original_height: int,
        scale_ratio: float = 1.0,
        device_pixel_ratio: float = 1.0,
    ):
        """
        Args:
            original_width: 原图宽度（像素）
            original_height: 原图高度（像素）
            scale_ratio: 截图压缩比（原图 / 缩略图），默认 1.0 表示无压缩
            device_pixel_ratio: 设备像素比，默认 1.0
        """
        self.original_width = original_width
        self.original_height = original_height
        self.scale_ratio = scale_ratio if scale_ratio > 0 else 1.0
        self.dpr = device_pixel_ratio if device_pixel_ratio > 0 else 1.0

    def normalize_to_absolute(self, bbox: List[float]) -> List[float]:
        """将 VLM 归一化坐标 [0,1000] 转换为 CSS 逻辑像素

        Args:
            bbox: 归一化坐标 [x1, y1, x2, y2]（范围 0-1000）

        Returns:
            CSS 逻辑像素坐标 [x1, y1, x2, y2]
        """
        if not bbox or len(bbox) < 4:
            return bbox

        x1, y1, x2, y2 = bbox[0], bbox[1], bbox[2], bbox[3]

        # 归一化坐标 → 缩略图物理像素
        scaled_w = self.original_width / self.scale_ratio
        scaled_h = self.original_height / self.scale_ratio
        sx1 = x1 * scaled_w / 1000.0
        sy1 = y1 * scaled_h / 1000.0
        sx2 = x2 * scaled_w / 1000.0
        sy2 = y2 * scaled_h / 1000.0

        # 缩略图物理像素 → 原图物理像素
        ox1 = sx1 * self.scale_ratio
        oy1 = sy1 * self.scale_ratio
        ox2 = sx2 * self.scale_ratio
        oy2 = sy2 * self.scale_ratio

        # 原图物理像素 → CSS 逻辑像素
        cx1 = ox1 / self.dpr
        cy1 = oy1 / self.dpr
        cx2 = ox2 / self.dpr
        cy2 = oy2 / self.dpr

        return [cx1, cy1, cx2, cy2]

    def normalize_point(self, x: float, y: float) -> Tuple[float, float]:
        """转换单个点坐标"""
        bbox = self.normalize_to_absolute([x, y, x, y])
        return bbox[0], bbox[1]

    def get_bbox_center(self, bbox: List[float]) -> Tuple[float, float]:
        """获取 bbox 中心点"""
        cx = (bbox[0] + bbox[2]) / 2
        cy = (bbox[1] + bbox[3]) / 2
        return self.normalize_point(cx, cy)

    def transform_controls(self, controls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """批量转换控件列表的坐标

        转换规则：
        - control 本身的 bbox
        - 每个 option 的 bbox
        - next_button_bbox

        坐标保留小数位以提高精度。
        """
        transformed = []
        for ctrl in controls:
            c = dict(ctrl)
            # 转换控件整体 bbox
            if "bbox" in c and c["bbox"]:
                c["bbox"] = [round(v, 2) for v in self.normalize_to_absolute(c["bbox"])]

            # 转换每个 option 的 bbox
            if "options" in c and isinstance(c["options"], list):
                c["options"] = [
                    dict(opt, bbox=[round(v, 2) for v in self.normalize_to_absolute(opt["bbox"])])
                    if opt.get("bbox")
                    else opt
                    for opt in c["options"]
                ]

            transformed.append(c)
        return transformed

    def transform_next_button(self, next_button_bbox: Optional[List[float]]) -> Optional[List[float]]:
        """转换推进按钮坐标"""
        if not next_button_bbox:
            return None
        return [round(v, 2) for v in self.normalize_to_absolute(next_button_bbox)]

    def get_controls_for_annotation(self, controls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """获取用于标注的控件信息（带像素坐标）"""
        result = []
        for ctrl in controls:
            c = {
                "control_id": ctrl.get("control_id", ""),
                "kind": ctrl.get("kind", ""),
                "question_text": ctrl.get("question_text", ""),
            }
            c["bbox"] = [round(v, 2) for v in self.normalize_to_absolute(ctrl.get("bbox", []))]
            c["center"] = self.get_bbox_center(ctrl.get("bbox", []))
            c["options"] = [
                {
                    "label": opt.get("label", ""),
                    "bbox": [round(v, 2) for v in self.normalize_to_absolute(opt.get("bbox", []))],
                    "has_control": opt.get("has_control", "none"),
                }
                for opt in ctrl.get("options", [])
            ]
            result.append(c)
        return result

    def viewport_to_full_page(self, vp_x: float, vp_y: float, scroll_y: float) -> Tuple[float, float]:
        """将视口坐标转换为全页坐标

        Args:
            vp_x: 视口内 X（相对视口左上角）
            vp_y: 视口内 Y（相对视口左上角）
            scroll_y: 页面垂直滚动量

        Returns:
            全页坐标系下的 (x, y)
        """
        return vp_x, vp_y + scroll_y

    def full_page_to_viewport(self, page_x: float, page_y: float, scroll_y: float) -> Tuple[float, float]:
        """将全页坐标转换为视口坐标"""
        return page_x, page_y - scroll_y
