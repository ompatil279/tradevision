FROM node:24-bookworm-slim AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1 API_ORIGIN=http://backend:8000
RUN npm run build && npm prune --omit=dev

FROM node:24-bookworm-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 API_ORIGIN=http://backend:8000
COPY --from=builder --chown=node:node /app ./
USER node
CMD ["npm", "start", "--", "-H", "0.0.0.0"]
