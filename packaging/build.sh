#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
project=$(pwd)
out="$project/dist"
name=dno-keytrainer-0.2.1
mkdir -p "$out"
work="$out/.rpmbuild"
mkdir "$work" || { echo "Каталог сборки занят: $work" >&2; exit 1; }
trap 'rm -rf "$work"' EXIT
mkdir -p "$out" "$work/SOURCES"
epoch=${SOURCE_DATE_EPOCH:-1796428800}
export SOURCE_DATE_EPOCH="$epoch"
tar --exclude=./dist --exclude=./releases --exclude=./.git --exclude=__pycache__ --exclude='*.pyc' \
    --mode=u+rwX,go+rX --sort=name --mtime="@$epoch" --owner=0 --group=0 --numeric-owner \
    --transform="s,^\\.,$name," -cf - . | gzip -n > "$work/SOURCES/$name.tar.gz"
cp packaging/dno-keytrainer.spec "$work/"
touch -d "@$epoch" "$work/dno-keytrainer.spec" "$work/SOURCES/$name.tar.gz"
rpmbuild -ba --define "_tmppath $work" --define "_dbpath $work/rpmdb" --define "_topdir $work" --define "_buildhost localhost" \
    --define "use_source_date_epoch_as_buildtime 1" --define "clamp_mtime_to_source_date_epoch 1" \
    --define "_prefix /usr" --define "_docdir /usr/share/doc" --define "_licensedir /usr/share/licenses" \
    "$work/dno-keytrainer.spec"
cp "$work"/RPMS/noarch/*.rpm "$work"/SRPMS/*.rpm "$work"/SOURCES/*.tar.gz "$out/"
chmod 644 "$out"/*.rpm "$out"/*.tar.gz
(cd "$out" && sha256sum *.rpm *.tar.gz > SHA256SUMS)
