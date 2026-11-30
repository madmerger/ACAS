#!/usr/bin/env bash
set -euo pipefail

root=$(realpath "${1:-.}")
results=$(realpath -m "${2:?Usage: scan-dependencies.sh ROOT RESULTS}")
mkdir -p "$results"
rm -f "$results/results.sarif"
stage=$(mktemp -d)
config=$(mktemp)
trap 'rm -rf "$stage"; rm -f "$config"' EXIT

if [[ -f "$root/java/pom.xml" ]]; then
  (
    cd "$root/java"
    ./mvnw -B -ntp -DskipTests install
    ./mvnw -B -ntp org.cyclonedx:cyclonedx-maven-plugin:2.9.3:makeAggregateBom \
      -DincludeTestScope=true -DoutputFormat=json -DoutputName=bom
  )
  test -s "$root/java/target/bom.json"
fi

tar -C "$root" --exclude=.git --exclude=target --exclude=pom.xml -cf - . |
  tar -C "$stage" -xf -
if [[ -f "$root/java/pom.xml" ]]; then
  cp "$root/java/target/bom.json" "$stage/java/bom.json"
fi

if ! find "$stage" -type f \( -name bom.json -o -name 'requirements*.txt' \
  -o -name Package.resolved -o -name Package.swift -o -name package-lock.json \
  -o -name yarn.lock -o -name poetry.lock -o -name uv.lock \) -print -quit | grep -q .; then
  echo 'SKIP: no dependency sources present'
  exit 0
fi

status=0
docker run --rm \
  --volume "$stage:/workspace:ro" \
  --volume "$results:/results" \
  --volume "$config:/trusted/osv-scanner.toml:ro" \
  --workdir /workspace \
  --entrypoint /root/osv-scanner \
  ghcr.io/google/osv-scanner-action:v2.7.1@sha256:3fa25659351c9a5527b30d73b6f3c2ee0bcac106d6220948211d87379d08f243 \
  scan source --recursive --config=/trusted/osv-scanner.toml \
  --format=sarif --output-file=/results/results.sarif . || status=$?

if [[ -f "$results/results.sarif" ]]; then
  python3 "$(dirname "$0")/normalize-sarif.py" "$results/results.sarif"
fi
exit "$status"
