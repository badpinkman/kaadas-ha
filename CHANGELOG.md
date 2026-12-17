# 更新日志

## 1.3.4.2（2026-12-17）

- 修复：门铃、预警没有任何记录时服务端省略 `data` 字段，导致对应实体报错「Invalid Kaadas record list」并变为不可用。
- 改用 `device_registry.async_get_device_by_identifier`，替换 HA 2027.8 将移除的 `async_get_device`。最低 Home Assistant 版本提高到 2026.12。
- 文档：README 增加 fork 说明、使用建议、已知问题和维护方法；manifest 的文档和问题反馈链接指向本仓库。

## 1.3.4.1（2026-12-17）

- 隐私：门铃抓拍图不再写入 `/config/www/kaadas/`（经 `/local/` 免登录可访问），只通过需要登录的图像实体提供。
- 稳定性：抓拍图下载改用 HA 共享连接池，图片旋转移到后台线程，不再阻塞事件循环。
- 连续 10 分钟取不到数据时弹出 HA 通知提醒重新登录，恢复后自动撤销。
- 预警、门铃默认轮询间隔改为 15 秒。

## 1.3.4（上游）

fork 起点：[MF-142/kaadas](https://github.com/MF-142/kaadas) 提交 `89b97f7`。
