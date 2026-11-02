# -*- coding: utf-8 -*-
"""
AdsPower Browser Local API 客户端

作者: zhandi1949@gmail.com wx:fhai7890

文档: docs/adspower-api-non-v1.md

API 端点与方法的对应关系：
- GET  /status                          -> status()
- GET  /api/v2/browser-profile/active   -> profile_active()
- POST /api/v2/browser-profile/start     -> profile_start()
- POST /api/v2/browser-profile/stop     -> profile_stop()
- POST /api/v2/browser-profile/stop-all -> profile_stop_all()
- POST /api/v2/browser-profile/list     -> query_profiles()
- POST /api/v2/browser-profile/create   -> profile_create()
- POST /api/v2/browser-profile/update   -> profile_update()
- POST /api/v2/browser-profile/delete  -> profile_delete()
- POST /api/v2/browser-profile/cookies  -> profile_cookies()
- POST /api/v2/browser-profile/ua      -> profile_ua()
- POST /api/v2/browser-profile/new-fingerprint -> new_fingerprint()
- POST /api/v2/proxy-list/create       -> proxy_create()
- POST /api/v2/proxy-list/update       -> proxy_update()
- POST /api/v2/proxy-list/list         -> proxy_list()
- POST /api/v2/proxy-list/delete        -> proxy_delete()
"""
import atexit
import httpx
from typing import Any, Dict, List, Optional

from loguru import logger


class AdsPowerClient:
    """
    AdsPower Browser Local API 客户端

    方法名与 API 端点保持一致
    """

    def __init__(self, api_url: str = "http://localhost:50325", api_key: str = "", timeout: int = 120):
        self.api_url = api_url.rstrip("/")
        self.api_key = api_key
        self.timeout = float(timeout)
        self.client = httpx.AsyncClient(timeout=self.timeout)

    def configure(self, api_url: str = None, api_key: str = None, timeout: int = None) -> None:
        """动态更新客户端配置（api_url / api_key / timeout）。

        仅在 timeout 变化（或 client 已关闭）时才重建 httpx client：
        httpx.AsyncClient 构造需要加载系统证书链，Windows 下可达数秒，
        每次关闭/启动窗口都重建会让单个窗口操作多花 5s 以上。
        """
        if api_url is not None:
            self.api_url = api_url.rstrip("/")
        if api_key is not None:
            self.api_key = api_key
        new_timeout = self.timeout if timeout is None else float(timeout)
        if self.client is not None and not self.client.is_closed and new_timeout == self.timeout:
            return
        self.timeout = new_timeout
        self.client = httpx.AsyncClient(timeout=self.timeout)

    async def close(self):
        """关闭 HTTP 客户端"""
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.close()

    def _headers(self) -> Dict[str, str]:
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """
        通用请求方法

        参数:
            method: HTTP 方法 (GET, POST 等)
            endpoint: API 端点路径
            **kwargs: 其他传递给 httpx 请求的参数

        返回:
            响应 JSON 数据
        """
        url = f"{self.api_url}{endpoint}"
        kwargs.setdefault("headers", {})
        kwargs["headers"].update(self._headers())
        auth = "yes" if self.api_key else "no"
        auth_info = f"[auth={auth}"
        if self.api_key:
            auth_info += f", auth=Bearer {self.api_key[:4]}**** (len={len(self.api_key)})]"
        else:
            auth_info += "]"
        logger.info(f"AdsPower API 请求: {method} {url} {auth_info}")
        try:
            response = await self.client.request(method, url, timeout=self.timeout, **kwargs)
            response.raise_for_status()
            data = response.json()
            code = data.get("code", "?") if isinstance(data, dict) else "?"
            msg = str(data.get("msg", ""))[:80] if isinstance(data, dict) else str(data)[:80]
            logger.info(f"AdsPower API 响应: code={code}, msg={msg}")
            return data
        except httpx.TimeoutException as e:
            logger.error(f"请求超时（{self.timeout}s）: {e}")
            return {"error": f"请求超时（{self.timeout}s），请检查 AdsPower Browser 是否已启动", "timeout": True}
        except httpx.ConnectError as e:
            logger.error(f"连接失败: {e}")
            return {"error": "无法连接到 AdsPower Browser，请检查 AdsPower Browser 是否已启动", "connect_error": True}
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP {e.response.status_code}: {e.response.text}")
            return {"error": str(e), "status_code": e.response.status_code, "response_text": e.response.text}
        except httpx.HTTPError as e:
            logger.error(f"请求失败: {e}")
            return {"error": str(e)}
        except Exception as e:
            logger.error(f"请求异常: {e}")
            return {"error": f"请求异常: {str(e)}"}

    async def verify_api_access(self) -> Dict[str, Any]:
        """
        用 /api/v2/browser-tags/list（不需要 profile 参数）验证 api_key 是否有效。
        错误分类：
          - 未配置 api_key  → "未填写 API Key"
          - 格式错误 / 匹配失败 → "API Key 无效"
          - 网络不可达 → "无法连接到 AdsPower Browser"
          - code != 0 其他 → 具体 msg
        """
        if not self.api_key:
            return {"ok": False, "message": "未填写 AdsPower API Key"}

        # 先用 /status 确认端口可达
        status = await self.status()
        if status.get("error"):
            return {
                "ok": False,
                "message": status.get("error") or "无法连接到 AdsPower Browser",
                "connect_error": True,
            }

        # 再用需要鉴权的 tags/list 确认 key 有效
        result = await self.tag_list(limit=1, page=1)
        if isinstance(result, dict) and result.get("code") == 0:
            return {"ok": True, "message": "连接成功"}

        msg = (result.get("msg") if isinstance(result, dict) else "") or str(result)
        msg_lower = msg.lower()
        if "require api-key" in msg_lower:
            return {"ok": False, "message": "未填写 API Key"}
        if "api key mismatch" in msg_lower:
            return {"ok": False, "message": "API Key 无效（分组密钥不匹配）"}
        if isinstance(result, dict) and result.get("error"):
            return {"ok": False, "message": result["error"]}
        return {"ok": False, "message": msg or "连接失败"}

    # ==================== 状态接口 ====================

    async def status(self) -> Dict[str, Any]:
        """
        GET /status
        检查 AdsPower Browser 接口状态

        返回:
            接口状态
        """
        return await self._request("GET", "/status")

    # ==================== 浏览器环境管理 ====================

    async def profile_active(self) -> List[Dict[str, Any]]:
        """
        GET /api/v2/browser-profile/active
        检查启动状态（当前设备）

        返回:
            活跃 Profile 列表
        """
        result = await self._request("GET", "/api/v2/browser-profile/active")
        if isinstance(result, dict) and "data" in result:
            profiles = result.get("data", [])
            if isinstance(profiles, list):
                return profiles
        return []

    async def list_profiles(
        self,
        page: int = 1,
        page_size: int = 100,
    ) -> List[Dict[str, Any]]:
        """
        POST /api/v2/browser-profile/list
        获取浏览器窗口列表

        参数:
            page: 页码
            page_size: 每页数量

        返回:
            Profile 列表
        """
        result = await self._request(
            "POST",
            "/api/v2/browser-profile/list",
            json={"page": page, "limit": page_size},
        )
        if not isinstance(result, dict):
            return []
        data = result.get("data", {})
        if not isinstance(data, dict):
            return []
        profiles = data.get("list", [])
        if isinstance(profiles, list):
            return [p for p in profiles if isinstance(p, dict)]
        return []

    async def profile_start(
        self,
        profile_id: str,
        headless: bool = False,
        launch_args: Optional[List[str]] = None,
        delete_cache: bool = False,
        proxy_detection: bool = True,
        last_opened_tabs: bool = True,
        password_filling: bool = False,
        password_saving: bool = False,
        cdp_mask: bool = True,
        device_scale: str = "1",
    ) -> Dict[str, Any]:
        """
        POST /api/v2/browser-profile/start
        启动已存在的浏览器环境

        参数:
            profile_id: 环境 ID
            headless: 是否无头模式
            launch_args: 启动参数列表
            delete_cache: 启动时清除缓存
            proxy_detection: 代理检测
            last_opened_tabs: 恢复上次标签页
            password_filling: 密码自动填充
            password_saving: 密码保存提示
            cdp_mask: CDP 屏蔽
            device_scale: 设备像素比

        返回:
            启动响应
        """
        def b(v: bool) -> str:
            return "1" if v else "0"

        payload: Dict[str, Any] = {
            "profile_id": profile_id,
            "headless": b(headless),
            "delete_cache": b(delete_cache),
            "proxy_detection": b(proxy_detection),
            "last_opened_tabs": b(last_opened_tabs),
            "password_filling": b(password_filling),
            "password_saving": b(password_saving),
            "cdp_mask": b(cdp_mask),
            "device_scale": device_scale,
        }
        if launch_args:
            payload["launch_args"] = launch_args

        return await self._request("POST", "/api/v2/browser-profile/start", json=payload)

    async def profile_stop(self, profile_id: str) -> Dict[str, Any]:
        """
        POST /api/v2/browser-profile/stop
        关闭浏览器环境

        参数:
            profile_id: 环境 ID

        返回:
            关闭响应
        """
        return await self._request("POST", "/api/v2/browser-profile/stop", json={"profile_id": profile_id})

    async def profile_stop_all(self) -> Dict[str, Any]:
        """
        POST /api/v2/browser-profile/stop-all
        关闭所有浏览器环境

        返回:
            关闭响应
        """
        return await self._request("POST", "/api/v2/browser-profile/stop-all")

    async def query_profiles(
        self,
        profile_ids: Optional[List[str]] = None,
        tag_ids: Optional[List[str]] = None,
        tags_filter: str = "include",
        name: Optional[str] = None,
        name_filter: str = "include",
        group_id: Optional[str] = None,
        limit: int = 10,
        page: int = 1,
    ) -> Dict[str, Any]:
        """
        POST /api/v2/browser-profile/list
        查询浏览器环境列表（返回原始 API 响应）

        参数:
            profile_ids: 环境 ID 列表
            tag_ids: 标签 ID 列表
            tags_filter: 标签过滤方式 ("include"/"exclude")
            name: 环境名称（模糊匹配）
            name_filter: 名称过滤方式 ("include"/"exclude")
            group_id: 分组 ID
            limit: 每页数量
            page: 页码

        返回:
            环境列表响应
        """
        payload: Dict[str, Any] = {
            "tags_filter": tags_filter,
            "name_filter": name_filter,
            "limit": limit,
            "page": page,
        }
        if profile_ids:
            payload["profile_id"] = profile_ids
        if tag_ids:
            payload["tag_ids"] = tag_ids
        if name:
            payload["name"] = name
        if group_id:
            payload["group_id"] = group_id

        return await self._request("POST", "/api/v2/browser-profile/list", json=payload)

    async def profile_create(
        self,
        name: str,
        group_id: str = "0",
        remark: str = "",
        country: str = "",
        region: str = "",
        city: str = "",
        ip: str = "",
        ipchecker: str = "IP2Location",
        proxy_type: str = "none",
        proxy_host: str = "",
        proxy_port: str = "",
        proxy_user: str = "",
        proxy_password: str = "",
        proxyid: str = "",
        proxy_soft: str = "other",
        tabs: Optional[List[str]] = None,
        fingerprint_config: Optional[Dict[str, Any]] = None,
        platform_account: Optional[List[Dict[str, Any]]] = None,
        cookie: str = "",
        ignore_cookie_error: str = "1",
        profile_tag_ids: Optional[List[str]] = None,
        username: str = "",
        password: str = "",
        no_proxy: bool = False,
    ) -> Dict[str, Any]:
        """
        POST /api/v2/browser-profile/create
        新建浏览器环境

        参数:
            name: 环境名称
            group_id: 分组 ID
            remark: 环境备注
            country: 国家代码
            region: 地区
            city: 城市
            ip: 代理 IP
            ipchecker: IP 检查器
            proxy_type: 代理类型 (http/https/socks5/ssh/none)
            proxy_host: 代理主机
            proxy_port: 代理端口
            proxy_user: 代理用户名
            proxy_password: 代理密码
            proxyid: 随机代理 ID
            proxy_soft: 代理软件类型 (other/no_proxy/brightdata 等)
            tabs: 启动时打开的标签页
            fingerprint_config: 指纹配置
            platform_account: 平台账号列表
            cookie: Cookie 字符串
            ignore_cookie_error: 忽略 Cookie 错误
            profile_tag_ids: 标签 ID 列表
            username: 账号
            password: 密码

        返回:
            创建响应
        """
        payload: Dict[str, Any] = {
            "name": name,
            "group_id": group_id,
            "remark": remark,
        }

        if country:
            payload["country"] = country
        if region:
            payload["region"] = region
        if city:
            payload["city"] = city
        if ip:
            payload["ip"] = ip
        if ipchecker:
            payload["ipchecker"] = ipchecker
        
        # 代理配置统一走 user_proxy_config（AdsPower v2 以此字段为准）
        # 注意：proxy_soft="other" 表示自定义代理，必须携带 host/port 等字段
        if no_proxy:
            payload["user_proxy_config"] = {"proxy_soft": "no_proxy"}
        elif proxy_soft:
            user_proxy_config: Dict[str, Any] = {"proxy_soft": proxy_soft}
            if proxy_type and proxy_type != "none":
                user_proxy_config["proxy_type"] = proxy_type
                if proxy_host:
                    user_proxy_config["proxy_host"] = proxy_host
                if proxy_port:
                    user_proxy_config["proxy_port"] = proxy_port
                if proxy_user:
                    user_proxy_config["proxy_user"] = proxy_user
                if proxy_password:
                    user_proxy_config["proxy_password"] = proxy_password
            payload["user_proxy_config"] = user_proxy_config
        elif proxy_type and proxy_type != "none":
            # 旧的 proxy 配置方式（兼容）
            payload["proxy"] = {
                "type": proxy_type,
                "host": proxy_host,
                "port": proxy_port,
                "user": proxy_user,
                "password": proxy_password,
            }
        if proxyid:
            payload["proxyid"] = proxyid
        if tabs:
            payload["tabs"] = tabs
        if fingerprint_config:
            payload["fingerprint_config"] = fingerprint_config
        if platform_account:
            payload["platform_account"] = platform_account
        payload["cookie"] = cookie
        if ignore_cookie_error:
            payload["ignore_cookie_error"] = ignore_cookie_error
        if profile_tag_ids:
            payload["profile_tag_ids"] = profile_tag_ids
        if username:
            payload["username"] = username
        if password:
            payload["password"] = password

        return await self._request("POST", "/api/v2/browser-profile/create", json=payload)

    async def profile_update(
        self,
        profile_id: str,
        name: Optional[str] = None,
        remark: Optional[str] = None,
        country: Optional[str] = None,
        region: Optional[str] = None,
        city: Optional[str] = None,
        ip: Optional[str] = None,
        ipchecker: Optional[str] = None,
        proxy_type: Optional[str] = None,
        proxy_host: Optional[str] = None,
        proxy_port: Optional[str] = None,
        proxy_user: Optional[str] = None,
        proxy_password: Optional[str] = None,
        proxyid: Optional[str] = None,
        proxy_soft: Optional[str] = None,
        tabs: Optional[List[str]] = None,
        fingerprint_config: Optional[Dict[str, Any]] = None,
        profile_tag_ids: Optional[List[str]] = None,
        cookie: Optional[str] = None,
        no_proxy: bool = False,
    ) -> Dict[str, Any]:
        """
        POST /api/v2/browser-profile/update
        更新浏览器环境

        参数:
            profile_id: 环境 ID
            name: 环境名称
            remark: 环境备注
            country: 国家代码
            region: 地区
            city: 城市
            ip: 代理 IP
            ipchecker: IP 检查器
            proxy_type: 代理类型
            proxy_host: 代理主机
            proxy_port: 代理端口
            proxy_user: 代理用户名
            proxy_password: 代理密码
            proxyid: 随机代理 ID
            proxy_soft: 代理软件类型 (other/no_proxy/brightdata 等)，使用 user_proxy_config 方式
            tabs: 启动时打开的标签页
            fingerprint_config: 指纹配置
            profile_tag_ids: 标签 ID 列表
            cookie: Cookie 字符串（传入空字符串以清除）
            no_proxy: 无代理（清除代理配置）

        返回:
            更新响应
        """
        payload: Dict[str, Any] = {"profile_id": profile_id}

        if name is not None:
            payload["name"] = name
        if remark is not None:
            payload["remark"] = remark
        if country is not None:
            payload["country"] = country
        if region is not None:
            payload["region"] = region
        if city is not None:
            payload["city"] = city
        if ip is not None:
            payload["ip"] = ip
        if ipchecker is not None:
            payload["ipchecker"] = ipchecker
        
        # 代理配置统一走 user_proxy_config（AdsPower v2 以此字段为准）
        # 注意：proxy_soft="other" 表示自定义代理，必须携带 host/port 等字段
        if no_proxy:
            payload["user_proxy_config"] = {"proxy_soft": "no_proxy"}
        elif proxy_soft:
            user_proxy_config: Dict[str, Any] = {"proxy_soft": proxy_soft}
            if proxy_type is not None and proxy_type != "none":
                user_proxy_config["proxy_type"] = proxy_type
                if proxy_host:
                    user_proxy_config["proxy_host"] = proxy_host
                if proxy_port:
                    user_proxy_config["proxy_port"] = proxy_port
                if proxy_user:
                    user_proxy_config["proxy_user"] = proxy_user
                if proxy_password:
                    user_proxy_config["proxy_password"] = proxy_password
            payload["user_proxy_config"] = user_proxy_config
        elif proxy_type is not None:
            payload["proxy"] = {"type": proxy_type}
            if proxy_host:
                payload["proxy"]["host"] = proxy_host
            if proxy_port:
                payload["proxy"]["port"] = proxy_port
            if proxy_user:
                payload["proxy"]["user"] = proxy_user
            if proxy_password:
                payload["proxy"]["password"] = proxy_password
        if proxyid is not None:
            payload["proxyid"] = proxyid
        if tabs is not None:
            payload["tabs"] = tabs
        if fingerprint_config is not None:
            payload["fingerprint_config"] = fingerprint_config
        if profile_tag_ids is not None:
            payload["profile_tag_ids"] = profile_tag_ids
        if cookie is not None:
            payload["cookie"] = cookie

        return await self._request("POST", "/api/v2/browser-profile/update", json=payload)

    async def profile_delete(self, profile_ids: List[str]) -> Dict[str, Any]:
        """
        POST /api/v2/browser-profile/delete
        删除浏览器环境

        参数:
            profile_ids: 环境 ID 列表

        返回:
            删除响应
        """
        return await self._request("POST", "/api/v2/browser-profile/delete", json={"profile_id": profile_ids})

    async def profile_cookies(self, profile_id: str) -> Dict[str, Any]:
        """
        GET /api/v2/browser-profile/cookies
        查询环境 cookies

        参数:
            profile_id: 环境 ID

        返回:
            Cookies 数据
        """
        return await self._request("GET", f"/api/v2/browser-profile/cookies?profile_id={profile_id}")

    async def profile_ua(self, profile_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        POST /api/v2/browser-profile/ua
        查询环境 User-Agent

        参数:
            profile_ids: 环境 ID 列表

        返回:
            User-Agent 列表
        """
        payload: Dict[str, Any] = {}
        if profile_ids:
            payload["profile_id"] = profile_ids

        return await self._request("POST", "/api/v2/browser-profile/ua", json=payload)

    async def new_fingerprint(self, profile_ids: List[str]) -> Dict[str, Any]:
        """
        POST /api/v2/browser-profile/new-fingerprint
        生成新指纹

        参数:
            profile_ids: 环境 ID 列表

        返回:
            生成响应
        """
        return await self._request("POST", "/api/v2/browser-profile/new-fingerprint", json={"profile_id": profile_ids})

    async def delete_cache(
        self,
        profile_ids: List[str],
        cache_types: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        POST /api/v2/browser-profile/delete-cache
        清除缓存

        参数:
            profile_ids: 环境 ID 列表
            cache_types: 缓存类型列表 (history, image_file 等)

        返回:
            清除响应
        """
        if cache_types is None:
            cache_types = ["history", "image_file"]
        return await self._request(
            "POST",
            "/api/v2/browser-profile/delete-cache",
            json={"profile_id": profile_ids, "type": cache_types},
        )

    # ==================== 标签管理 ====================

    async def tag_list(
        self,
        tag_ids: Optional[List[str]] = None,
        page: int = 1,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """
        POST /api/v2/browser-tags/list
        查询标签列表

        参数:
            tag_ids: 标签 ID 列表
            page: 页码
            limit: 每页数量

        返回:
            标签列表
        """
        payload: Dict[str, Any] = {"page": page, "limit": limit}
        if tag_ids:
            payload["ids"] = tag_ids

        return await self._request("POST", "/api/v2/browser-tags/list", json=payload)

    async def tag_create(
        self,
        tags: List[Dict[str, str]],
    ) -> Dict[str, Any]:
        """
        POST /api/v2/browser-tags/create
        创建标签

        参数:
            tags: 标签列表 [{"name": "标签名", "color": "lightGreen"}, ...]

        返回:
            创建响应
        """
        return await self._request("POST", "/api/v2/browser-tags/create", json={"tags": tags})

    async def tag_update(
        self,
        tags: List[Dict[str, str]],
    ) -> Dict[str, Any]:
        """
        POST /api/v2/browser-tags/update
        更新标签

        参数:
            tags: 标签列表 [{"id": "1", "name": "标签名", "color": "lightGreen"}, ...]

        返回:
            更新响应
        """
        return await self._request("POST", "/api/v2/browser-tags/update", json={"tags": tags})

    async def tag_delete(self, tag_ids: List[str]) -> Dict[str, Any]:
        """
        POST /api/v2/browser-tags/delete
        删除标签

        参数:
            tag_ids: 标签 ID 列表

        返回:
            删除响应
        """
        return await self._request("POST", "/api/v2/browser-tags/delete", json={"ids": tag_ids})

    # ==================== 代理管理 ====================

    async def proxy_list(
        self,
        proxy_ids: Optional[List[str]] = None,
        limit: int = 10,
        page: int = 1,
    ) -> Dict[str, Any]:
        """
        POST /api/v2/proxy-list/list
        查询代理列表

        参数:
            proxy_ids: 代理 ID 列表
            limit: 每页数量
            page: 页码

        返回:
            代理列表响应
        """
        payload: Dict[str, Any] = {
            "limit": str(limit),
            "page": str(page),
        }
        if proxy_ids:
            payload["proxy_id"] = proxy_ids

        return await self._request("POST", "/api/v2/proxy-list/list", json=payload)

    async def proxy_create(
        self,
        proxies: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        POST /api/v2/proxy-list/create
        批量创建代理

        参数:
            proxies: 代理配置列表，示例:
                [{"type": "http", "host": "192.168.0.1", "port": "8000",
                  "user": "username", "password": "password",
                  "ipchecker": "ip2location", "remark": "测试代理"}]

        返回:
            创建响应
        """
        return await self._request("POST", "/api/v2/proxy-list/create", json=proxies)

    async def proxy_update(
        self,
        proxy_id: str,
        proxy_type: Optional[str] = None,
        host: Optional[str] = None,
        port: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        proxy_url: Optional[str] = None,
        ipchecker: Optional[str] = None,
        remark: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        POST /api/v2/proxy-list/update
        更新代理

        参数:
            proxy_id: 代理 ID
            proxy_type: 代理类型 (http/https/socks5/ssh)
            host: 代理主机
            port: 代理端口
            user: 用户名
            password: 密码
            proxy_url: 刷新 URL
            ipchecker: IP 检查器
            remark: 备注

        返回:
            更新响应
        """
        payload: Dict[str, Any] = {"proxy_id": proxy_id}

        if proxy_type is not None:
            payload["type"] = proxy_type
        if host is not None:
            payload["host"] = host
        if port is not None:
            payload["port"] = port
        if user is not None:
            payload["user"] = user
        if password is not None:
            payload["password"] = password
        if proxy_url is not None:
            payload["proxy_url"] = proxy_url
        if ipchecker is not None:
            payload["ipchecker"] = ipchecker
        if remark is not None:
            payload["remark"] = remark

        return await self._request("POST", "/api/v2/proxy-list/update", json=payload)

    async def proxy_delete(self, proxy_ids: List[str]) -> Dict[str, Any]:
        """
        POST /api/v2/proxy-list/delete
        删除代理

        参数:
            proxy_ids: 代理 ID 列表

        返回:
            删除响应
        """
        return await self._request("POST", "/api/v2/proxy-list/delete", json={"proxy_id": proxy_ids})

    # ==================== 便捷函数 ====================


async def launch_profile(
    profile_id: str,
    headless: str = "0",
    launch_args: Optional[List[str]] = None,
    delete_cache: str = "0",
) -> Dict[str, Any]:
    """
    便捷函数：通过 profile_id 启动浏览器环境

    参数:
        profile_id: 环境 ID
        headless: 是否无头模式
        launch_args: 启动参数
        delete_cache: 启动时清除缓存

    返回:
        启动响应
    """
    client = AdsPowerClient()
    try:
        return await client.profile_start(
            profile_id=profile_id,
            headless=headless,
            launch_args=launch_args,
            delete_cache=delete_cache,
        )
    finally:
        await client.close()


async def stop_profile(profile_id: str) -> bool:
    """
    便捷函数：停止浏览器环境

    参数:
        profile_id: 环境 ID

    返回:
        是否成功
    """
    client = AdsPowerClient()
    try:
        result = await client.profile_stop(profile_id)
        return "error" not in result
    finally:
        await client.close()


# 导出默认实例（进程退出时自动关闭）
default_client = AdsPowerClient()
atexit.register(lambda: None)  # placeholder, see shutdown_default_client below


async def shutdown_default_client() -> None:
    """关闭默认客户端（应在 FastAPI lifespan 中调用）"""
    global default_client
    if default_client is not None:
        await default_client.close()
        default_client = None


# ==================== 代理便捷函数 ====================


async def create_proxy(
    proxy_type: str,
    host: str,
    port: str,
    user: Optional[str] = None,
    password: Optional[str] = None,
    ipchecker: str = "ip2location",
    remark: str = "",
) -> Dict[str, Any]:
    """
    便捷函数：创建单个代理

    参数:
        proxy_type: 代理类型 (http/https/socks5/ssh)
        host: 代理主机
        port: 代理端口
        user: 用户名 (可选)
        password: 密码 (可选)
        ipchecker: IP 检查器
        remark: 备注

    返回:
        创建响应
    """
    client = AdsPowerClient()
    try:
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

        return await client.proxy_create([proxy_config])
    finally:
        await client.close()


async def list_proxies(
    proxy_ids: Optional[List[str]] = None,
    limit: int = 10,
    page: int = 1,
) -> Dict[str, Any]:
    """
    便捷函数：查询代理列表

    参数:
        proxy_ids: 代理 ID 列表 (可选)
        limit: 每页数量
        page: 页码

    返回:
        代理列表响应
    """
    client = AdsPowerClient()
    try:
        return await client.proxy_list(proxy_ids=proxy_ids, limit=limit, page=page)
    finally:
        await client.close()


async def update_proxy(
    proxy_id: str,
    proxy_type: Optional[str] = None,
    host: Optional[str] = None,
    port: Optional[str] = None,
    user: Optional[str] = None,
    password: Optional[str] = None,
    ipchecker: Optional[str] = None,
    remark: Optional[str] = None,
) -> Dict[str, Any]:
    """
    便捷函数：更新代理

    参数:
        proxy_id: 代理 ID
        proxy_type: 代理类型
        host: 代理主机
        port: 代理端口
        user: 用户名
        password: 密码
        ipchecker: IP 检查器
        remark: 备注

    返回:
        更新响应
    """
    client = AdsPowerClient()
    try:
        return await client.proxy_update(
            proxy_id=proxy_id,
            proxy_type=proxy_type,
            host=host,
            port=port,
            user=user,
            password=password,
            ipchecker=ipchecker,
            remark=remark,
        )
    finally:
        await client.close()


async def delete_proxy(proxy_ids: List[str]) -> Dict[str, Any]:
    """
    便捷函数：删除代理

    参数:
        proxy_ids: 代理 ID 列表

    返回:
        删除响应
    """
    client = AdsPowerClient()
    try:
        return await client.proxy_delete(proxy_ids)
    finally:
        await client.close()
