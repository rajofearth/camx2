# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS base
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

FROM base AS deps
RUN npm install --global pnpm@11.25.0
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile --ignore-scripts

FROM deps AS build
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl && rm -rf /var/lib/apt/lists/*
COPY . .
ARG CAMX2_FETCH_MODELS=1
ARG CAMX2_FETCH_YOLO26=0
ARG NEXT_PUBLIC_LMSTUDIO_BASE_URL=http://host.docker.internal:1234
ENV CAMX2_FETCH_YOLO26=${CAMX2_FETCH_YOLO26} CAMX2_FETCH_MODELS=${CAMX2_FETCH_MODELS} NEXT_PUBLIC_LMSTUDIO_BASE_URL=${NEXT_PUBLIC_LMSTUDIO_BASE_URL}
RUN node scripts/hydrate-models.mjs
RUN pnpm exec tsc --noEmit && pnpm test && pnpm build && node scripts/finalize-standalone.mjs

FROM base AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates ffmpeg && rm -rf /var/lib/apt/lists/* && mkdir -p /app/tmp /media /app/.next/cache && chown -R node:node /app
ENV NODE_ENV=production HOSTNAME=0.0.0.0 PORT=3000 \
    CAMX2_EXECUTION_PROVIDER=cpu CAMX2_MODEL_DIR=/app/public/models CAMX2_DATA_DIR=/app/tmp \
    CAMX2_MEDIA_ROOT=/media FFMPEG_PATH=/usr/bin/ffmpeg FFPROBE_PATH=/usr/bin/ffprobe
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
COPY --from=build --chown=node:node /app/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
