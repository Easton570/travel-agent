# Travel Agent Frontend

Vue 3 + TypeScript frontend for the Travel Agent API.

## Stack

- Vue 3 Composition API
- Vue Router
- Ant Design Vue
- Axios
- 高德地图 JS API（结果页地图）
- html2canvas + jsPDF（导出）

## Project layout

```
frontend/
  src/
    types/index.ts        ← from app/Frontend_type.ts (aligned with backend)
    services/api.ts       ← from app/api.ts
    views/HomePage.vue    ← from app/Home_Page.ts
    views/ResultPage.vue  ← map + export from Home_Page.ts
    router/index.ts
```

## Run

```bash
# backend
python TravelAgent.py serve

# frontend
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open http://localhost:5173

## Env

| Variable | Description |
|---|---|
| `VITE_API_BASE_URL` | API prefix, default `/api` (proxied to `:8000`) |
| `VITE_AMAP_WEB_KEY` | 高德 **Web端(JS API)** Key（结果页地图） |
| `VITE_AMAP_SECURITY_CODE` | 高德安全密钥 `securityJsCode`（新 Key 必填） |

### 地图 Key 申请

1. 打开 [高德开放平台控制台](https://console.amap.com/dev/key/app)
2. 创建应用 → 添加 Key → 平台选择 **Web端(JS API)**
3. 白名单添加：`localhost`、`127.0.0.1`
4. 复制 **Key** → `VITE_AMAP_WEB_KEY`
5. 复制 **安全密钥** → `VITE_AMAP_SECURITY_CODE`
6. `cp .env.example .env` 填入后 **重启** `npm run dev`

> 后端 MCP 用的是 `AMAP_MAPS_API_KEY`（Web服务），前端地图用的是 **Web端 Key**，两者不同。
