# -*- coding: utf-8 -*-
"""
AdsPower Browser 浏览器管理器

作者: zhandi1949@gmail.com wx:fhai7890

协调浏览器操作的中央管理器
"""
import asyncio
import json
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

from loguru import logger
from core.adspower.client import AdsPowerClient
from core.config import settings

try:
    import websockets
    _HAS_WEBSOCKETS = True
except ImportError:
    _HAS_WEBSOCKETS = False


# OS 类型 → AdsPower random_ua 的 ua_system_version 映射表
_UA_OS_VERSION_MAP = {
    "Windows":   "Windows 11",
    "Mac OS X":  "Mac OS X 15",
    "Android":   "Android 13",
    "iOS":       "iOS 17",
    "Linux":     "Linux",
}


def _os_type_to_ua_version(os_type: str) -> Optional[str]:
    """将 OS 类型映射为 AdsPower random_ua 的 ua_system_version 值。"""
    if not os_type:
        return None
    label = os_type.strip()
    if label == "mac":
        label = "Mac OS X"
    return _UA_OS_VERSION_MAP.get(label)


# 指纹中声明的虚拟桌面分辨率；浏览器窗口也按此基准计算，避免与宿主显示器绑定
DESKTOP_SCREEN_WIDTH = 1920
DESKTOP_SCREEN_HEIGHT = 1080

# 只有桌面系统才声明分辨率，移动端环境不设置
_DESKTOP_OS_TYPES = {"windows", "mac os x", "linux"}

# 字体白名单：只暴露西文字体，屏蔽系统中文字体（微软雅黑/宋体/黑体等），
# 避免页面通过字体探测识别出中文系统，与 en-US 语言和代理 IP 不一致。
# 名称必须是 AdsPower 字体列表（docs/adspower-appendix.md「字体」章节）中存在的字体。
_WINDOWS_SAFE_FONTS = [
    "Arial", "Arial Black", "Calibri", "Calibri Light", "Cambria", "Cambria Math",
    "Candara", "Candara Light", "Comic Sans MS", "Consolas", "Constantia", "Corbel",
    "Corbel Light", "Courier New", "Ebrima", "Franklin Gothic Medium", "Gabriola",
    "Georgia", "Impact", "Lucida Console", "Lucida Sans Unicode", "Microsoft Sans Serif",
    "Palatino Linotype", "Segoe Print", "Segoe Script", "Segoe UI", "Segoe UI Black",
    "Segoe UI Semibold", "Sylfaen", "Symbol", "Tahoma", "Times New Roman", "Trebuchet MS",
    "Verdana", "Webdings", "Wingdings", "Marlett",
]
_MAC_SAFE_FONTS = [
    "Arial", "Arial Black", "Avenir", "Avenir Next", "Baskerville", "Courier",
    "Courier New", "Didot", "Futura", "Geneva", "Georgia", "Helvetica", "Helvetica Neue",
    "Lucida Grande", "Menlo", "Monaco", "Optima", "Palatino", "PT Sans", "Symbol",
    "Times", "Times New Roman", "Trebuchet MS", "Verdana",
]


def _build_fingerprint_config(
    os_type: str,
    extra: Optional[Dict[str, Any]] = None,
    webrtc_mode: str = "ip",
) -> Dict[str, Any]:
    """
    根据 os_type 构造 fingerprint_config。

    - UA 按 os_type 显式指定，避免 UA 平台与浏览器实际内核不一致
    - WebRTC 按全局配置：ip 用代理 IP 替换真实 IP / disabled 禁用
    - 字体只暴露西文字体白名单，屏蔽中文等 CJK 字体，避免字体探测暴露中文系统
    - 时区/语言/定位均跟随代理 IP
    - 桌面系统声明固定分辨率，与窗口尺寸使用同一基准
    """
    ua_version = _os_type_to_ua_version(os_type)
    desktop_os = (not os_type) or os_type.strip().lower() in _DESKTOP_OS_TYPES

    fc: Dict[str, Any] = {
        "webrtc": "proxy" if webrtc_mode == "ip" else "disabled",
        "automatic_timezone": "1",
        "location_switch": "1",
        "language_switch": "1",
        "page_language_switch": "1",
    }
    if desktop_os:
        fc["screen_resolution"] = f"{DESKTOP_SCREEN_WIDTH}_{DESKTOP_SCREEN_HEIGHT}"
        fc["fonts"] = _MAC_SAFE_FONTS if (os_type or "").strip().lower() == "mac os x" else _WINDOWS_SAFE_FONTS
    if ua_version:
        fc["random_ua"] = {
            "ua_browser": ["chrome"],
            "ua_system_version": [ua_version],
        }

    if extra:
        fc = {**extra, **fc}  # random_ua / 分辨率由 os_type 决定，其余字段保留 extra

    logger.info(f"[_build_fingerprint_config] os_type={os_type!r} -> {fc}")
    return fc


async def open_url_in_new_tab(ws_endpoint: str, url: str, timeout: float = 15.0) -> bool:
    """
    通过 CDP WebSocket 在浏览器中打开新标签页。

    使用 Target.createTarget 在 browser-level WebSocket 上直接创建新的 page target，
    避免需要先 attach 到现有 target 的复杂流程。

    参数:
        ws_endpoint: WebSocket 地址（格式 ws://host:port/...）
        url: 目标 URL
        timeout: 连接超时（秒）

    返回:
        是否成功
    """
    if not _HAS_WEBSOCKETS:
        logger.warning("websockets 库未安装，无法通过 CDP 打开新标签页")
        return False

    try:
        async with websockets.connect(ws_endpoint, max_size=10 * 1024 * 1024, ping_timeout=None) as ws:
            msg_id = [0]

            async def send(method: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
                msg_id[0] += 1
                mid = msg_id[0]
                payload = json.dumps({"id": mid, "method": method, "params": params or {}})
                await ws.send(payload)
                while True:
                    resp = await asyncio.wait_for(ws.recv(), timeout=timeout)
                    data = json.loads(resp)
                    if data.get("id") == mid:
                        return data

            result = await send("Target.createTarget", {"url": url})
            if result and result.get("result", {}).get("targetId"):
                target_id = result["result"]["targetId"]
                logger.info(f"CDP 新标签已打开: url={url}, targetId={target_id}")
                return True

            logger.warning(f"Target.createTarget 未返回 targetId: {result}")
            return False

    except asyncio.TimeoutError:
        logger.warning(f"CDP 连接超时，URL: {url}")
        return False
    except websockets.exceptions.ConnectionClosed as e:
        logger.warning(f"CDP WebSocket 连接关闭: {e}")
        return False
    except Exception as e:
        logger.warning(f"CDP 打开新标签页失败: {e}")
        return False


def parse_proxy_url(proxy_url: str) -> Optional[Dict[str, Any]]:
    """
    解析代理连接字符串。

    支持格式：
    - host:port
    - host:port:username:password
    - protocol://host:port
    - protocol://username:password@host:port

    返回 AdsPower 代理配置格式。
    """
    if not proxy_url or not proxy_url.strip():
        return None

    raw_value = proxy_url.strip()

    try:
        if "://" in raw_value:
            from urllib.parse import urlparse

            parsed = urlparse(raw_value)
            protocol = (parsed.scheme or "http").lower()
            if protocol not in {"http", "https", "socks5", "ssh"}:
                logger.warning(f"不支持的代理协议: {protocol}, proxy_url={proxy_url}")
                return None
            if not parsed.hostname or not parsed.port:
                logger.warning(f"代理格式错误，应包含 host 和 port: {proxy_url}")
                return None

            proxy: Dict[str, Any] = {
                "type": protocol,
                "host": parsed.hostname,
                "port": str(parsed.port),
            }
            if parsed.username:
                proxy["user"] = parsed.username
            if parsed.password:
                proxy["password"] = parsed.password
            return proxy

        parts = raw_value.split(":")
        if len(parts) not in (2, 4):
            logger.warning(
                "代理格式错误，应为 host:port、host:port:username:password、"
                f"protocol://host:port 或 protocol://username:password@host:port: {proxy_url}"
            )
            return None

        host = parts[0]
        port = parts[1]
        has_auth = len(parts) == 4

        proxy = {"type": "http", "host": host, "port": port}
        if has_auth:
            proxy["user"] = parts[2]
            proxy["password"] = parts[3]

        return proxy
    except (ValueError, IndexError) as e:
        logger.warning(f"解析代理失败: {proxy_url}, 错误: {e}")
        return None


@dataclass
class BrowserInstance:
    """浏览器实例数据类"""
    id: int
    task_id: int
    profile_id: Optional[str] = None
    debug_port: Optional[str] = None
    ws_endpoint: Optional[str] = None
    status: str = "created"
    country: Optional[str] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None


class AdsPowerManager:
    """AdsPower Browser 操作管理器"""

    def __init__(self):
        self.client = AdsPowerClient(
            api_url=settings.adspower.api_url,
            api_key=settings.adspower.api_key,
        )
        self.active_browsers: Dict[int, BrowserInstance] = {}
        self._lock = asyncio.Lock()

    async def close(self):
        """关闭所有资源"""
        await self.client.close()

    async def health_check(self) -> bool:
        """
        检查 AdsPower Browser 是否运行中

        通过调用 /status 端点判断
        """
        try:
            result = await self.client.status()
            if isinstance(result, dict):
                code = result.get("code", -1)
                return code == 0
            return False
        except Exception:
            return False

    async def get_active_profiles(self) -> List[Dict[str, Any]]:
        """获取所有活跃的 Profile"""
        return await self.client.profile_active()

    async def get_all_profiles(self) -> List[Dict[str, Any]]:
        """获取所有 Profile 列表（用于创建阶段判断窗口是否已存在）"""
        return await self.client.list_profiles()

    async def launch_profile(
        self,
        browser_id: int,
        task_id: int,
        profile_id: str,
        country: str,
        headless: bool = False,
        launch_args: Optional[List[str]] = None,
        delete_cache: bool = False,
        task_url: Optional[str] = None,
        proxy_type: str = "",
        proxy_host: str = "",
        proxy_port: str = "",
        proxy_user: str = "",
        proxy_password: str = "",
        proxyid: str = "",
        proxy_soft: str = "other",
        fingerprint_config: Optional[Dict[str, Any]] = None,
        os_type: str = "",
        webrtc_mode: str = "ip",
    ) -> BrowserInstance:
        """
        启动浏览器环境。

        完整流程：
        1. 若 profile 当前正在运行，先通过 profile_stop 关闭它
        2. 用任务配置（代理、国家、指纹等）同步更新 profile
        3. 调用 profile_start 启动浏览器

        不同步标签页，不保留历史，每次启动都是全新环境。

        参数:
            browser_id: 数据库浏览器 ID
            task_id: 数据库任务 ID
            profile_id: Profile ID（环境 ID）
            country: 国家代码
            headless: 是否无头模式
            launch_args: 启动参数列表
            delete_cache: 启动时清除缓存（默认 False，保留 profile 历史状态）
            task_url: 启动后打开的 URL
            proxy_type: 代理类型
            proxy_host: 代理主机
            proxy_port: 代理端口
            proxy_user: 代理用户名
            proxy_password: 代理密码
            proxyid: 随机代理 ID
            proxy_soft: 代理软件类型 (other/no_proxy/brightdata 等)，使用 user_proxy_config 方式
            fingerprint_config: 指纹配置
            os_type: 操作系统类型

        返回:
            浏览器实例
        """
        async with self._lock:
            instance = BrowserInstance(
                id=browser_id,
                task_id=task_id,
                profile_id=profile_id,
                status="starting",
                country=country,
            )

            try:
                logger.info(
                    f"准备启动 Profile: browser_id={browser_id}, profile_id={profile_id}, "
                    f"country={country}, proxyid={proxyid}, proxy_soft={proxy_soft}"
                )

                # 1. 若当前有运行中的实例，先关闭它
                try:
                    stop_result = await self.client.profile_stop(profile_id)
                    stop_code = stop_result.get("code", -1)
                    if stop_code == 0:
                        logger.info(f"已关闭运行中的 Profile: profile_id={profile_id}")
                    elif stop_code == 2011005:
                        logger.info(f"Profile 未运行，无需关闭: profile_id={profile_id}")
                    else:
                        logger.warning(f"关闭 Profile 时收到非零响应: {stop_result}")
                except Exception as stop_err:
                    logger.warning(f"关闭 Profile 时出错（继续启动）: {stop_err}")

                # 2. 检查 UA 是否匹配，必要时删除重建
                new_profile_id = await self._rebuild_profile_for_os(
                    profile_id=profile_id,
                    country=country,
                    proxy_type=proxy_type,
                    proxy_host=proxy_host,
                    proxy_port=proxy_port,
                    proxy_user=proxy_user,
                    proxy_password=proxy_password,
                    proxyid=proxyid,
                    proxy_soft=proxy_soft,
                    os_type=os_type,
                    webrtc_mode=webrtc_mode,
                )

                # 3. 同步任务配置到 profile（使用新 profile_id 若已重建）
                await self.sync_profile_config(
                    profile_id=new_profile_id,
                    country=country,
                    proxy_type=proxy_type,
                    proxy_host=proxy_host,
                    proxy_port=proxy_port,
                    proxy_user=proxy_user,
                    proxy_password=proxy_password,
                    proxyid=proxyid,
                    proxy_soft=proxy_soft,
                    fingerprint_config=fingerprint_config,
                    os_type=os_type,
                    webrtc_mode=webrtc_mode,
                )

                # 4. 启动浏览器
                args = list(launch_args) if launch_args else []
                result = await self.client.profile_start(
                    profile_id=new_profile_id,
                    headless=headless,
                    launch_args=args if args else None,
                    delete_cache=delete_cache,
                    last_opened_tabs=False,
                )

                logger.info(f"AdsPower 启动响应: {result}")

                if isinstance(result, dict):
                    code = result.get("code")
                    if code == 0:
                        data = result.get("data", {})
                        instance.debug_port = str(data.get("debug_port", ""))
                        instance.ws_endpoint = data.get("ws", {}).get("puppeteer", "")
                        instance.status = "running"
                        instance.profile_id = new_profile_id
                        instance.started_at = datetime.utcnow()
                        logger.info(
                            f"Profile 已启动: profile_id={new_profile_id}, ws={instance.ws_endpoint}"
                        )

                        if task_url and instance.ws_endpoint:
                            await open_url_in_new_tab(instance.ws_endpoint, task_url)
                    else:
                        msg = result.get("msg", "未知错误")
                        instance.status = "error"
                        instance.error_message = msg
                        logger.error(f"启动失败: {msg}")
                        raise Exception(msg)
                else:
                    instance.status = "error"
                    instance.error_message = "无效响应格式"
                    raise Exception("无效响应格式")

            except Exception as e:
                instance.status = "error"
                instance.error_message = str(e)
                logger.error(f"启动异常: {e}")
                raise
            finally:
                self.active_browsers[browser_id] = instance

            return instance

    async def _rebuild_profile_for_os(
        self,
        profile_id: str,
        country: str,
        proxy_type: str,
        proxy_host: str,
        proxy_port: str,
        proxy_user: str,
        proxy_password: str,
        proxyid: str,
        proxy_soft: str = "other",
        os_type: str = "",
        webrtc_mode: str = "ip",
    ) -> str:
        """
        检查 profile 的 UA 是否与目标 OS 类型匹配。

        若不匹配（说明 profile_update 无法修改已有 profile 的 UA），
        则删除旧 profile 并重建一个，再返回新 profile_id。

        参数:
            profile_id: 原 profile_id
            os_type: 目标 OS 类型

        返回:
            可用的 profile_id（可能是新的）
        """
        if not os_type:
            return profile_id

        try:
            ua_result = await self.client.profile_ua(profile_ids=[profile_id])
            logger.info(f"[UA检查] profile_id={profile_id}, profile_ua响应: {ua_result}")
        except Exception as ua_err:
            logger.warning(f"[UA检查] 查询UA失败，跳过重建: {ua_err}")
            return profile_id

        # 解析当前 UA（响应结构: data.list，不是 data.ua_list）
        current_ua = None
        try:
            ua_list = ua_result.get("data", {}).get("list", [])
            if ua_list:
                current_ua = ua_list[0].get("ua", "")
        except Exception:
            pass

        # 用 OS 标识符判断当前 UA 的操作系统
        # Windows UA: "Windows NT 10.0" / Android UA: "Android 13" / iOS UA: "iPhone; CPU iPhone OS"
        # Mac UA: "Mac OS X" / Linux UA: "X11; Linux"
        _UA_OS_KEYWORD_MAP = {
            "Windows": ["Windows NT", "Windows"],
            "Android": ["Android"],
            "iOS": ["iPhone", "iPad"],
            "Mac OS X": ["Mac OS X"],
            "Linux": ["X11", "Linux"],
        }
        ua_keywords = _UA_OS_KEYWORD_MAP.get(os_type, [])
        os_mismatch = current_ua and ua_keywords and not any(kw in current_ua for kw in ua_keywords)

        if os_mismatch:
            logger.warning(
                f"[UA检查] UA不匹配: profile_id={profile_id}, "
                f"当前UA={current_ua}, 期望OS={os_type}，将删除重建"
            )
            try:
                del_result = await self.client.profile_delete(profile_ids=[profile_id])
                logger.info(f"[UA检查] 删除旧profile响应: {del_result}")
            except Exception as del_err:
                logger.error(f"[UA检查] 删除profile失败，跳过重建: {del_err}")
                return profile_id

            # 重建（沿用相同参数，空 proxyid 时使用 no_proxy）
            new_profile_name = f"rebuild_{profile_id}"
            create_result = await self.create_profile(
                name=new_profile_name,
                country=country,
                proxy_type=proxy_type,
                proxy_host=proxy_host,
                proxy_port=proxy_port,
                proxy_user=proxy_user,
                proxy_password=proxy_password,
                proxyid=proxyid,
                proxy_soft=proxy_soft,
                remark=f"重建自 {profile_id}",
                os_type=os_type,
                no_proxy=(not bool(proxyid or proxy_host)),
                webrtc_mode=webrtc_mode,
            )
            new_id = None
            if create_result.get("code") == 0:
                new_id = create_result.get("data", {}).get("profile_id")
            if new_id:
                logger.info(f"[UA检查] 重建profile成功: 旧={profile_id}, 新={new_id}")
                return new_id
            else:
                logger.error(f"[UA检查] 重建profile失败，返回原profile_id: {create_result}")
                return profile_id

        return profile_id

    async def stop_browser(self, browser_id: int) -> bool:
        """
        停止浏览器窗口

        参数:
            browser_id: 浏览器 ID

        返回:
            是否成功
        """
        async with self._lock:
            if browser_id not in self.active_browsers:
                logger.warning(f"浏览器 {browser_id} 不存在")
                return False

            instance = self.active_browsers[browser_id]

            # 如果已经关闭，直接返回成功
            if instance.status in ("closed", "stopped"):
                logger.info(f"浏览器 {browser_id} 已经处于 {instance.status} 状态")
                return True

            try:
                if instance.profile_id:
                    result = await self.client.profile_stop(instance.profile_id)
                    if isinstance(result, dict):
                        code = result.get("code", -1)
                        if code == 0:
                            instance.status = "closed"
                            instance.closed_at = datetime.utcnow()
                            logger.info(f"浏览器 {browser_id} 已停止")
                            return True
                        elif code == 2011005:
                            # 浏览器未运行（可能已经关闭）
                            instance.status = "closed"
                            instance.closed_at = datetime.utcnow()
                            logger.info(f"浏览器 {browser_id} 未运行，标记为已关闭")
                            return True
                        else:
                            msg = result.get("msg", "未知错误")
                            logger.warning(f"停止浏览器失败: {msg}")
                            return False
                    else:
                        logger.warning(f"停止失败: 无效响应")
                        return False
                else:
                    instance.status = "closed"
                    instance.closed_at = datetime.utcnow()
                    return True

            except Exception as e:
                logger.error(f"停止浏览器 {browser_id} 时出错: {e}")
                # 即使出错也尝试标记为已关闭状态
                instance.status = "closed"
                instance.closed_at = datetime.utcnow()
                return False

    async def get_browser(self, browser_id: int) -> Optional[BrowserInstance]:
        """根据 ID 获取浏览器实例"""
        return self.active_browsers.get(browser_id)

    async def get_all_browsers(self) -> List[BrowserInstance]:
        """获取所有活跃的浏览器实例"""
        return list(self.active_browsers.values())

    async def list_profiles(
        self,
        profile_ids: Optional[List[str]] = None,
        tag_ids: Optional[List[str]] = None,
        name: Optional[str] = None,
        limit: int = 100,
        page: int = 1,
    ) -> Dict[str, Any]:
        """
        查询环境列表

        参数:
            profile_ids: 环境 ID 列表
            tag_ids: 标签 ID 列表
            name: 环境名称（模糊匹配）
            limit: 每页数量
            page: 页码

        返回:
            环境列表
        """
        return await self.client.query_profiles(
            profile_ids=profile_ids,
            tag_ids=tag_ids,
            name=name,
            limit=limit,
            page=page,
        )

    async def create_profile(
        self,
        name: str,
        country: str = "",
        region: str = "",
        city: str = "",
        proxy_type: str = "none",
        proxy_host: str = "",
        proxy_port: str = "",
        proxy_user: str = "",
        proxy_password: str = "",
        proxyid: str = "",
        proxy_soft: str = "other",
        tabs: Optional[List[str]] = None,
        fingerprint_config: Optional[Dict[str, Any]] = None,
        remark: str = "",
        os_type: str = "",
        no_proxy: bool = False,
        webrtc_mode: str = "ip",
    ) -> Dict[str, Any]:
        """
        创建新的浏览器环境

        参数:
            name: 环境名称
            country: 国家代码
            region: 地区
            city: 城市
            proxy_type: 代理类型 (http/https/socks5/ssh/none)
            proxy_host: 代理主机
            proxy_port: 代理端口
            proxy_user: 代理用户名
            proxy_password: 代理密码
            proxyid: AdsPower 代理 ID ("random" / "no_proxy" / 具体 ID)
            proxy_soft: 代理软件类型 (other/no_proxy/brightdata 等)，使用 user_proxy_config 方式
            tabs: 启动时打开的标签页
            fingerprint_config: 指纹配置
            remark: 备注
            os_type: 操作系统类型 ("Windows" / "Mac OS X" / "Android" / "iOS" / "Linux")，
                    配合 random_ua 生成对应系统的随机 UA
            webrtc_mode: WebRTC 策略，disabled 禁用 / ip 使用代理 IP 覆盖

        返回:
            创建响应
        """
        # 根据 os_type 构造 fingerprint_config，确保 UA 与操作系统一致
        fingerprint_config = _build_fingerprint_config(os_type, fingerprint_config, webrtc_mode)

        return await self.client.profile_create(
            name=name,
            country=country,
            region=region,
            city=city,
            proxy_type=proxy_type,
            proxy_host=proxy_host,
            proxy_port=proxy_port,
            proxy_user=proxy_user,
            proxy_password=proxy_password,
            proxyid=proxyid if not no_proxy else "",
            proxy_soft=proxy_soft,
            tabs=tabs,
            fingerprint_config=fingerprint_config,
            remark=remark,
            no_proxy=no_proxy,
        )

    async def create_adspower_proxy(
        self,
        proxy_type: str,
        host: str,
        port: str,
        user: str = "",
        password: str = "",
        ipchecker: str = "ip2location",
        remark: str = "",
    ) -> str:
        """
        在 AdsPower 中创建代理并返回其 proxy_id

        返回:
            proxy_id 字符串，失败返回空字符串
        """
        proxy_config = {
            "type": proxy_type,
            "host": host,
            "port": port,
            "ipchecker": ipchecker,
        }
        if user:
            proxy_config["user"] = user
        if password:
            proxy_config["password"] = password
        if remark:
            proxy_config["remark"] = remark

        result = await self.client.proxy_create([proxy_config])
        if result.get("code") == 0:
            data = result.get("data", {})
            proxy_ids = data.get("proxy_id", [])
            if proxy_ids and len(proxy_ids) > 0:
                return str(proxy_ids[0])
        logger.warning(f"AdsPower 创建代理失败: {result}")
        return ""

    async def sync_profile_config(
        self,
        profile_id: str,
        country: str = "",
        proxy_type: str = "",
        proxy_host: str = "",
        proxy_port: str = "",
        proxy_user: str = "",
        proxy_password: str = "",
        proxyid: str = "",
        proxy_soft: str = "other",
        fingerprint_config: Optional[Dict[str, Any]] = None,
        os_type: str = "",
        webrtc_mode: str = "ip",
    ) -> bool:
        """
        将任务配置同步到 AdsPower 浏览器环境。

        在启动窗口前调用：用任务参数更新 profile 的代理、国家、指纹等配置。
        AdsPower 要求先 update 再 start，且 update 是幂等的。

        参数:
            profile_id: 环境 ID
            country: 国家代码
            proxy_type: 代理类型 (http/https/socks5/ssh/none)
            proxy_host: 代理主机
            proxy_port: 代理端口
            proxy_user: 代理用户名
            proxy_password: 代理密码
            proxyid: 随机代理 ID ("random" / "no_proxy" / 具体 ID)
            proxy_soft: 代理软件类型 (other/no_proxy/brightdata 等)，使用 user_proxy_config 方式
            fingerprint_config: 指纹配置
            os_type: 操作系统类型 (Windows/Mac OS X/Android/iOS/Linux)，
                    配合 random_ua 生成对应操作系统的 Chrome UA

        返回:
            是否同步成功
        """
        # 根据 os_type 构造 fingerprint_config，确保 UA 与操作系统一致
        fc = _build_fingerprint_config(os_type, fingerprint_config, webrtc_mode)

        no_proxy = not bool(proxyid or proxy_type)

        logger.info(f"[sync_profile_config] profile_id={profile_id}, os_type={os_type!r}, fc={fc}")

        result = await self.client.profile_update(
            profile_id=profile_id,
            country=country or None,
            proxy_type=proxy_type or None,
            proxy_host=proxy_host or None,
            proxy_port=proxy_port or None,
            proxy_user=proxy_user or None,
            proxy_password=proxy_password or None,
            proxyid=proxyid or None,
            proxy_soft=proxy_soft,
            fingerprint_config=fc,
            cookie="",
            no_proxy=no_proxy,
        )

        code = result.get("code", -1)
        if code == 0:
            logger.info(f"Profile 配置已同步: profile_id={profile_id}")
            return True
        else:
            logger.warning(f"Profile 配置同步失败: profile_id={profile_id}, msg={result.get('msg')}")
            return False

    async def update_adspower_proxy(
        self,
        proxy_id: str,
        proxy_type: str,
        host: str,
        port: str,
        user: str = "",
        password: str = "",
        ipchecker: str = "ip2location",
        remark: str = "",
    ) -> bool:
        """在 AdsPower 中更新代理"""
        result = await self.client.proxy_update(
            proxy_id=proxy_id,
            proxy_type=proxy_type,
            host=host,
            port=port,
            user=user,
            password=password,
            ipchecker=ipchecker,
            remark=remark,
        )
        return result.get("code") == 0

    async def delete_adspower_proxy(self, proxy_id: str) -> bool:
        """在 AdsPower 中删除代理"""
        result = await self.client.proxy_delete([proxy_id])
        return result.get("code") == 0


# 全局管理器实例
adspower_manager = AdsPowerManager()
