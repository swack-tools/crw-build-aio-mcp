# scripts/build-camoufox.sh reads these stages to override upstream's ubuntu:latest.
# Track Noble (24.04) digest updates. Newer tar fails under Rosetta.
FROM ubuntu:noble@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS local
FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd AS native
