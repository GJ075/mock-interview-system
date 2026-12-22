ARG NODE_IMAGE=node:22-alpine

FROM ${NODE_IMAGE} AS deps

USER root
WORKDIR /app

ARG NPM_REGISTRY=https://registry.npmjs.org/
COPY package.json package-lock.json ./
RUN npm config set registry "${NPM_REGISTRY}" \
    && npm ci --include=dev --no-audit --no-fund

FROM ${NODE_IMAGE} AS builder

USER root
WORKDIR /app

ARG NEXT_PUBLIC_API_URL=http://localhost:8100
ENV NEXT_TELEMETRY_DISABLED=1 \
    NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}

COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM ${NODE_IMAGE} AS runner

USER root
WORKDIR /app

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0

RUN rm -rf /app/* /app/.[!.]* 2>/dev/null || true
RUN (getent group nodejs >/dev/null || addgroup --system --gid 1001 nodejs) \
    && (id -u nextjs >/dev/null 2>&1 || adduser --system --uid 1001 --ingroup nodejs nextjs)

COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

USER nextjs

EXPOSE 3000

CMD ["node", "server.js"]
