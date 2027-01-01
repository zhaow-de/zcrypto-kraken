FROM debian:bookworm-slim

# A release moves both pins together with the version in the URL's directory and in the tar member.
ARG BITCOIN_TARBALL=bitcoin-32.2-x86_64-linux-gnu.tar.gz
ARG BITCOIN_SHA256=e0e6c28d2e692fc1ba9f8c2878bf34af58fbbef675c6b5f5eec144ff6b3a1294

# `&&` throughout, never `;`: the shell form runs `/bin/sh -c` without `-e`, so a `;` would extract a tarball whose check failed.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && cd /tmp \
    && curl -fsSL -o "${BITCOIN_TARBALL}" "https://bitcoincore.org/bin/bitcoin-core-32.2/${BITCOIN_TARBALL}" \
    && echo "${BITCOIN_SHA256}  ${BITCOIN_TARBALL}" | sha256sum -c - \
    && tar -xzf "${BITCOIN_TARBALL}" -C /usr/local/bin --strip-components=2 bitcoin-32.2/bin/bitcoind \
    && rm "${BITCOIN_TARBALL}" \
    && apt-get purge -y --auto-remove curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ENTRYPOINT ["bitcoind"]
