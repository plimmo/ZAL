# Этап 1: сборка
FROM node:20-slim AS builder

WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

# VITE_API_URL=/api — запросы к API уйдут через nginx-прокси
ENV VITE_API_URL=/api

RUN npm run build

# Этап 2: раздача через nginx
FROM nginx:1.27

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
