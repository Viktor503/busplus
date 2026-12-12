# Static frontend served by nginx, which also proxies /api/* to the API.
# Same origin for page and API: no CORS and no API URL baked into the JS.
FROM nginxinc/nginx-unprivileged:1.29-alpine
ARG APP_VERSION=dev
LABEL org.opencontainers.image.source="https://github.com/Viktor503/busplus" \
      org.opencontainers.image.title="busplus-web" \
      org.opencontainers.image.version="${APP_VERSION}"
# Security fixes newer than the base image; curl is not needed at runtime.
USER root
RUN apk upgrade --no-cache && apk del --no-cache curl
# API_UPSTREAM is filled in at container start by the image's envsubst step.
ENV API_UPSTREAM=api:8000
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY index.html styles.css app.js /usr/share/nginx/html/
COPY lib /usr/share/nginx/html/lib
# nginx-unprivileged already runs as uid 101; stated explicitly for scanners and readers.
USER 101
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s CMD wget -qO- http://127.0.0.1:8080/nginx-health || exit 1
