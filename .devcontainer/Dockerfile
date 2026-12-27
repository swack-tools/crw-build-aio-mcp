FROM public.ecr.aws/docker/library/node:26-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS node
FROM public.ecr.aws/docker/library/rust:1-slim-bookworm@sha256:47145dcd375f5f2a29b245a79009b5a341c6001cf42e9bff5f5e5ab9f4abf16a AS rust
FROM public.ecr.aws/docker/library/docker:29-cli@sha256:cc8dfc3346c62e18fef4a763004e6a4a09edbe23c2796b5a531bc416fea27439 AS docker

FROM public.ecr.aws/docker/library/ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bsdextrautils build-essential ca-certificates clang cmake curl git jq \
        libclang-dev libssl-dev openssh-client patch pkg-config python3 sudo unzip xz-utils \
    && rm -rf /var/lib/apt/lists/*

RUN printf 'ubuntu ALL=(ALL) NOPASSWD:ALL\n' > /etc/sudoers.d/ubuntu \
    && chmod 0440 /etc/sudoers.d/ubuntu

# act uses the Node executable in the runner image for JavaScript actions.
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=rust /usr/local/cargo/bin/rustup /usr/local/bin/rustup
RUN ln -s rustup /usr/local/bin/cargo \
    && ln -s rustup /usr/local/bin/rustc

COPY --from=docker /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker /usr/local/libexec/docker/cli-plugins/ /usr/local/libexec/docker/cli-plugins/
