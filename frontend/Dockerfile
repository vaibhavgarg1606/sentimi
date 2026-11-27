# Written but NOT yet built or run (see docs/decisions/0003-docker-postgres-deferred.md).
# Runs the Vite dev server (simple for local use; not a production image).
FROM node:22-alpine

WORKDIR /app
COPY package.json package-lock.json .npmrc ./
RUN npm ci

COPY . .

EXPOSE 5173
# vite.config.ts sets host: true so the server is reachable from outside the container.
CMD ["npm", "run", "dev"]
