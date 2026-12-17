"""Kaadas HTTP client, retaining endpoint versions and JSON bodies."""
from __future__ import annotations

import asyncio
import time

import aiohttp
from homeassistant.components import persistent_notification
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import API_BASE_URL, EVENT_ENDPOINT, DOORBELL_ENDPOINT, DEVICE_INFO_ENDPOINT, ALARM_ENDPOINT

ENDPOINT_NAMES = {EVENT_ENDPOINT: "event", DOORBELL_ENDPOINT: "doorbell", DEVICE_INFO_ENDPOINT: "info", ALARM_ENDPOINT: "alarm"}
VERSIONS = {"event": "20230913", "doorbell": "20230913", "info": "20231127", "alarm": "20231127"}
HEADER_FIELDS = {"token": "token", "user_agent": "User-Agent", "phone_name": "phoneName", "req_source": "reqSource", "lang": "lang"}

# Token 失效时接口只返回业务错误码（含义未公开），所以按持续失败时长判断连接失效。
OFFLINE_NOTIFY_AFTER = 600


class KaadasApi:
    def __init__(self, hass, token, wifi_sn, uid, user_agent, phone_name, settings=None, entry_id=""):
        self._hass = hass
        self.token, self.wifi_sn, self.uid = token, wifi_sn, uid
        self.user_agent, self.phone_name = user_agent, phone_name
        self.settings = settings or {}
        self._notification_id = f"kaadas_{entry_id}_offline"
        self._failing_since: float | None = None
        self._notified = False

    def _build_headers(self, ver, endpoint=None):
        headers = {"Host": "app.kaadas.com:34000", "token": self.token, "ver": ver, "reqSource": "app", "phoneName": self.phone_name, "lang": "zh_CN", "User-Agent": self.user_agent, "Connection": "keep-alive", "Content-Type": "application/json"}
        override = self.settings.get("headers", {}).get(ENDPOINT_NAMES.get(endpoint), {})
        for field, header in HEADER_FIELDS.items():
            if override.get(field):
                headers[header] = override[field]
        if endpoint == ALARM_ENDPOINT:
            headers["ver"] = self.settings.get("alarm_ver", "20231127")
        return headers

    def _mark_success(self):
        self._failing_since = None
        if self._notified:
            persistent_notification.async_dismiss(self._hass, self._notification_id)
            self._notified = False

    def _mark_failure(self):
        now = time.monotonic()
        if self._failing_since is None:
            self._failing_since = now
        elif not self._notified and now - self._failing_since >= OFFLINE_NOTIFY_AFTER:
            persistent_notification.async_create(
                self._hass,
                "超过 10 分钟无法从凯迪仕服务器获取门锁记录，开门识别已停止更新。"
                "多半是 Token 失效或账号在别处登录被挤下线：请到「设置 → 设备与服务 → 凯迪仕门锁 → 配置 → 连接与显示名称」重新登录。",
                "凯迪仕门锁连接失效",
                self._notification_id,
            )
            self._notified = True

    async def async_post(self, path, payload, ver):
        try:
            result = await self._request(path, payload, ver)
        except UpdateFailed:
            self._mark_failure()
            raise
        self._mark_success()
        return result

    async def _request(self, path, payload, ver):
        try:
            async with async_get_clientsession(self._hass).post(API_BASE_URL + path, json=payload, headers=self._build_headers(ver, path), timeout=10) as response:
                if response.status != 200:
                    raise UpdateFailed(f"Kaadas HTTP {response.status}")
                result = await response.json()
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            raise UpdateFailed("Kaadas request failed or returned invalid JSON") from None
        if not isinstance(result, dict):
            raise UpdateFailed("Kaadas response is not an object")
        if result.get("success") is False or str(result.get("code", 0)) not in ("0", "200", "None"):
            # Never expose the server message, headers or response body to logs.
            raise UpdateFailed("Kaadas API reported an error; check endpoint credentials")
        return result
