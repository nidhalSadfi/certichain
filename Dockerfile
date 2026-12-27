# Runs the website and its blockchain in one container. All data is in PostgreSQL. See README.md, "Host it for free".
FROM node:22-bookworm-slim AS contracts
WORKDIR /build
COPY contracts/package*.json ./
# --force: Ganache lists a macOS-only package as required.
RUN npm ci --force --no-audit --no-fund
COPY contracts/hardhat.config.js ./
COPY contracts/contracts ./contracts
RUN npx hardhat compile

FROM node:22-bookworm-slim AS node
WORKDIR /build
COPY hosting/package*.json ./
RUN npm ci --force --omit=dev --no-audit --no-fund

FROM python:3.13-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY backend/requirements.txt backend/requirements.lock.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt -c backend/requirements.lock.txt
COPY --from=node /build/node_modules hosting/node_modules
COPY --from=contracts /build/artifacts/contracts/CertificateRegistry.sol/CertificateRegistry.json hosting/
COPY hosting hosting
COPY frontend/public frontend/public
COPY backend backend
ENV DJANGO_DEBUG=false \
    BEHIND_PROXY=true \
    BLOCKCHAIN_RPC_URL=http://127.0.0.1:8545 \
    CONTRACT_ARTIFACT=/app/hosting/CertificateRegistry.json \
    DEPLOYMENT_FILE=/tmp/deployment.json \
    PGSSLMODE=verify-full \
    PGSSLROOTCERT=/etc/ssl/certs/ca-certificates.crt \
    PYTHONUNBUFFERED=1 \
    NODE_OPTIONS=--max-old-space-size=160
# Placeholder values: collecting static files needs no secret and no database.
RUN DJANGO_SECRET_KEY=x DB_NAME=x DB_USER=x DB_PASSWORD=x REGISTRY_OWNER_PRIVATE_KEY=x KEYSTORE_PASSPHRASE=x \
    BLOCKCHAIN_CHAIN_ID=1 python backend/manage.py collectstatic --noinput \
    && useradd --system app
USER app
CMD ["sh", "hosting/start.sh"]
