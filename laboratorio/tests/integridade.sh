#!/bin/sh
set -eu

raiz=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
cd "$raiz"
pasta=$(mktemp -d)

limpar() {
    for arquivo in gateway.jar discovery.jar manifesto-alterado.sha256; do
        if [ -f "$pasta/$arquivo" ]; then rm -- "$pasta/$arquivo"; fi
    done
    rmdir -- "$pasta"
}
trap limpar EXIT

docker compose cp gateway:/app/service.jar "$pasta/gateway.jar"
docker compose cp discovery:/app/service.jar "$pasta/discovery.jar"
sed '1s/^[a-f0-9]\{64\}/0000000000000000000000000000000000000000000000000000000000000000/' \
    laboratorio/gateway/dependencias.sha256 > "$pasta/manifesto-alterado.sha256"

imagem=$(awk 'NR == 1 { print $2 }' laboratorio/Dockerfile.spring)
docker run --rm --network none \
    --mount "type=bind,src=$raiz/laboratorio,dst=/laboratorio,readonly" \
    --mount "type=bind,src=$pasta,dst=/ensaio,readonly" \
    "$imagem" sh -ec '
        sh /laboratorio/verificar-jars.sh /ensaio/gateway.jar /laboratorio/gateway/dependencias.sha256
        sh /laboratorio/verificar-jars.sh /ensaio/discovery.jar /laboratorio/discovery/dependencias.sha256
        echo "OK manifestos correspondem aos JARs instalados."
        echo "Objetivo do teste é verificar os artefatos que entram no Gateway e no Eureka."
        codigo=0
        sh /laboratorio/verificar-jars.sh /ensaio/gateway.jar /ensaio/manifesto-alterado.sha256 >/dev/null || codigo=$?
        test "$codigo" -eq 1
        echo "OK manifesto com hash divergente recusado."
        echo "Objetivo do teste é confirmar que o verificador exige o hash esperado."
    '
