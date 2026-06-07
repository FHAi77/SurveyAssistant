# -*- coding: utf-8 -*-
"""
代理管理 API 路由

作者: zhandi1949@gmail.com wx:fhai7890

提供代理的增删改查 RESTful 接口，数据存储在本地数据库
"""
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from core.database import get_db
from core.adspower.manager import adspower_manager
import aiosqlite

router = APIRouter(prefix="/proxies", tags=["proxies"])


# ==================== 请求模型 ====================

class ProxyCreate(BaseModel):
    """创建代理请求"""
    name: str = Field(..., min_length=1, description="代理名称")
    protocol: str = Field(..., description="代理类型 http/https/socks5/ssh")
    host: str = Field(..., description="代理主机")
    port: str = Field(..., description="代理端口")
    user: Optional[str] = Field(None, description="用户名")
    password: Optional[str] = Field(None, description="密码")
    remark: Optional[str] = Field("", description="备注")
    country: str = Field("US", description="国家")


class ProxyUpdate(BaseModel):
    """更新代理请求"""
    proxy_id: int = Field(..., description="代理 ID")
    name: Optional[str] = Field(None, description="代理名称")
    protocol: Optional[str] = Field(None, description="代理类型")
    host: Optional[str] = Field(None, description="代理主机")
    port: Optional[str] = Field(None, description="代理端口")
    user: Optional[str] = Field(None, description="用户名")
    password: Optional[str] = Field(None, description="密码")
    remark: Optional[str] = Field(None, description="备注")


class ProxyDelete(BaseModel):
    """删除代理请求"""
    proxy_ids: List[int] = Field(..., description="代理 ID 列表")


# ==================== 路由 ====================

def _row_to_proxy(row) -> dict:
    return {
        "id": row[0],
        "name": row[1] or '',
        "country": row[2],
        "protocol": row[3],
        "host": row[4],
        "port": row[5],
        "username": row[6] or '',
        "password": row[7] or '',
        "adspower_proxy_id": row[8] or '',
        "is_active": row[9],
        "fail_count": row[10],
        "last_used_at": row[11],
        "created_at": row[12],
    }


@router.get("/list")
async def get_proxy_list(
    limit: int = 100,
    page: int = 1,
    db: aiosqlite.Connection = Depends(get_db)
):
    """
    查询代理列表（从本地数据库）

    参数:
        limit: 每页数量
        page: 页码

    返回:
        代理列表
    """
    offset = (page - 1) * limit

    async with db.execute(
        "SELECT COUNT(*) FROM proxies WHERE is_active = 1"
    ) as cursor:
        row = await cursor.fetchone()
        total = row[0] if row else 0

    async with db.execute(
        """
        SELECT id, name, country, protocol, host, port, username, password,
               adspower_proxy_id, is_active, fail_count, last_used_at, created_at
        FROM proxies WHERE is_active = 1
        ORDER BY id DESC
        LIMIT ? OFFSET ?
        """,
        (limit, offset)
    ) as cursor:
        rows = await cursor.fetchall()

    return {
        "success": True,
        "data": {
            "list": [_row_to_proxy(row) for row in rows],
            "total": total,
            "page": page,
            "page_size": limit,
        }
    }


@router.post("/create")
async def create_proxy(body: ProxyCreate, db: aiosqlite.Connection = Depends(get_db)):
    """创建代理，同步到 AdsPower"""
    try:
        # 1. 先在 AdsPower 中创建代理
        adspower_proxy_id = await adspower_manager.create_adspower_proxy(
            proxy_type=body.protocol,
            host=body.host,
            port=str(body.port),
            user=body.user or "",
            password=body.password or "",
            remark=body.remark or body.name,
        )

        # 2. 存入本地 DB
        cursor = await db.execute(
            """
            INSERT INTO proxies (name, country, protocol, host, port, username, password, remark, adspower_proxy_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (body.name, body.country, body.protocol, body.host, int(body.port),
             body.user or None, body.password or None, body.remark or '', adspower_proxy_id or None)
        )
        proxy_id = cursor.lastrowid
        await db.commit()

        async with db.execute(
            """
            SELECT id, name, country, protocol, host, port, username, password,
                   adspower_proxy_id, is_active, fail_count, last_used_at, created_at
            FROM proxies WHERE id = ?
            """,
            (proxy_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return {"success": True, "data": _row_to_proxy(row)}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/update")
async def update_proxy(body: ProxyUpdate, db: aiosqlite.Connection = Depends(get_db)):
    """更新代理，同步到 AdsPower"""
    async with db.execute(
        "SELECT adspower_proxy_id, protocol, host, port, username, password, remark FROM proxies WHERE id = ?",
        (body.proxy_id,)
    ) as cursor:
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="代理不存在")
        adspower_proxy_id = row[0]

    updates = []
    params = []
    new_protocol = body.protocol if body.protocol is not None else row[1]
    new_host = body.host if body.host is not None else row[2]
    new_port = str(body.port) if body.port is not None else str(row[3])
    new_user = body.user if body.user is not None else (row[4] or "")
    new_password = body.password if body.password is not None else (row[5] or "")
    new_remark = body.remark if body.remark is not None else (row[6] or "")

    if body.name is not None:
        updates.append("name = ?")
        params.append(body.name)
    if body.protocol is not None:
        updates.append("protocol = ?")
        params.append(body.protocol)
    if body.host is not None:
        updates.append("host = ?")
        params.append(body.host)
    if body.port is not None:
        updates.append("port = ?")
        params.append(int(body.port))
    if body.user is not None:
        updates.append("username = ?")
        params.append(body.user or None)
    if body.password is not None:
        updates.append("password = ?")
        params.append(body.password or None)
    if body.remark is not None:
        updates.append("remark = ?")
        params.append(body.remark or None)

    if updates:
        updates.append("updated_at = CURRENT_TIMESTAMP")
        params.append(body.proxy_id)
        await db.execute(
            f"UPDATE proxies SET {', '.join(updates)} WHERE id = ?",
            params
        )
        await db.commit()

        # 同步到 AdsPower
        if adspower_proxy_id:
            await adspower_manager.update_adspower_proxy(
                proxy_id=adspower_proxy_id,
                proxy_type=new_protocol,
                host=new_host,
                port=new_port,
                user=new_user,
                password=new_password,
                remark=new_remark,
            )

    async with db.execute(
        """
        SELECT id, name, country, protocol, host, port, username, password,
               adspower_proxy_id, is_active, fail_count, last_used_at, created_at
        FROM proxies WHERE id = ?
        """,
        (body.proxy_id,)
    ) as cursor:
        row = await cursor.fetchone()
        return {"success": True, "data": _row_to_proxy(row)}


@router.post("/delete")
async def delete_proxy(body: ProxyDelete, db: aiosqlite.Connection = Depends(get_db)):
    """删除代理（软删除），同时从 AdsPower 删除"""
    if not body.proxy_ids:
        return {"success": True, "data": {"deleted": 0}}

    placeholders = ','.join('?' * len(body.proxy_ids))

    # 查 adspower_proxy_id
    async with db.execute(
        f"SELECT adspower_proxy_id FROM proxies WHERE id IN ({placeholders})",
        body.proxy_ids
    ) as cursor:
        rows = await cursor.fetchall()

    # 从 AdsPower 删除
    for row in rows:
        adspower_id = row[0]
        if adspower_id:
            await adspower_manager.delete_adspower_proxy(adspower_id)

    # 软删除本地
    await db.execute(
        f"UPDATE proxies SET is_active = 0, updated_at = CURRENT_TIMESTAMP WHERE id IN ({placeholders})",
        body.proxy_ids
    )
    await db.commit()
    return {"success": True, "data": {"deleted": len(body.proxy_ids)}}
