# 电径 · 车载补能绕行推荐接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 沿线站点

`POST /actions/locate`

请求字段为 station (str)，corridor (str)，km (int)，detour (int)，plugs (list)，sockets (int)，kw (int)，online (bool)。首字段 `station` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `bad_mileage`、`bad_rating`、`unknown_plug`、`corridor_change`。

```json
{
  "station": "东口",
  "corridor": "G2",
  "km": 30,
  "detour": 1,
  "plugs": [
    "GB"
  ],
  "sockets": 8,
  "kw": 120,
  "online": true
}
```

### 厂商遥测解码

`POST /actions/decode`

请求字段为 station (str)，tick (int)，protocol (str)，payload (dict)。首字段 `station` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注free、power、queued、station_rev、usable。

常见拒绝代码包括 `unknown_station`、`old_packet`。

```json
{
  "station": "东口",
  "tick": 10,
  "protocol": "v2",
  "payload": {
    "occupied": 6,
    "watts": 60000,
    "queue": 0
  }
}
```

### 车辆补能需求

`POST /actions/travel`

请求字段为 journey (str)，corridor (str)，km (int)，reachable (int)，plug (str)，kwh (int)，budget (int)。首字段 `journey` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `invalid_range`、`invalid_car`、`route_reversed`。

```json
{
  "journey": "J",
  "corridor": "G2",
  "km": 20,
  "reachable": 43,
  "plug": "GB",
  "kwh": 30,
  "budget": 60
}
```

### 充电时延排序

`POST /actions/guide`

请求字段为 guide_id (str)，journey (str)，tick (int)。首字段 `guide_id` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注choices、reserves、eta、snapshots、travel_rev。

常见拒绝代码包括 `unknown_journey`、`stale_guidance`。

```json
{
  "guide_id": "H",
  "journey": "J",
  "tick": 11
}
```

### 导航有效性核对

`POST /actions/navigate`

请求字段为 route_id (str)，guide_id (str)，station (str)，tick (int)。首字段 `route_id` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注minutes。

常见拒绝代码包括 `already_started`、`not_confirmed`、`car_moved`、`refresh_guide`、`expired_pulse`。

```json
{
  "route_id": "R",
  "guide_id": "H",
  "station": "东口",
  "tick": 12
}
```
