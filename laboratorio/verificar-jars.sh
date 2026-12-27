#!/bin/sh
set -eu
export LC_ALL=C

arquivo=$1
manifesto=$2
pasta=$(mktemp -d)
trap 'rm -rf "$pasta"' EXIT

cd "$pasta"
jar xf "$arquivo" BOOT-INF/lib
sha256sum BOOT-INF/lib/*.jar > dependencias-empacotadas.sha256
diff -u "$manifesto" dependencias-empacotadas.sha256
