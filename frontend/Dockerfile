# dayribbon frontend — Vite 빌드 + nginx 정적 서빙
FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
# API 서버 주소를 빌드 시점에 주입 (예: --build-arg VITE_API_BASE=https://api.example.com)
ARG VITE_API_BASE=
ENV VITE_API_BASE=$VITE_API_BASE
# Windows 업로드 컨텍스트는 실행 권한이 유지되지 않아 .bin/vite 직접 실행이 실패한다 — node로 호출한다.
RUN node node_modules/vite/bin/vite.js build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
# 시작 시 envsubst가 렌더링한다 — Cloud Run은 PORT/BACKEND_URL/NGINX_RESOLVER 주입.
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
ENV PORT=80 BACKEND_URL=http://backend:8000 NGINX_RESOLVER=127.0.0.11 API_HOST=backend
EXPOSE 80
