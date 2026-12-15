# Dev-образ frontend NetScope: Node LTS и pnpm. Исходники монтируются из ./web,
# зависимости живут в Docker-томе node_modules, на хост ничего не ставится.
FROM node:26.15.0-alpine

RUN npm install -g pnpm@12.29.0

WORKDIR /app/web
EXPOSE 5173
CMD ["pnpm", "dev"]
