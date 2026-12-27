#!/bin/bash
set -euo pipefail
: "${VERSION:?release version required}"
arch=$(dpkg --print-architecture)
cpu=$(uname -m)
name=aio-crw
[[ $VERSION != *-nightly.* ]] || name=aio-crw-nightly
version=${VERSION//-/.}
mkdir -p pkg/usr/{lib,bin} pkg/DEBIAN out
tar -xzf setup.tgz -C pkg/usr/lib
mv pkg/usr/lib/setup "pkg/usr/lib/$name"
printf '#!/bin/sh\nexec node /usr/lib/%s/setup.cjs "$@"\n' "$name" > "pkg/usr/bin/$name-setup"
chmod 755 "pkg/usr/bin/$name-setup"
cat > pkg/DEBIAN/control <<CONTROL
Package: $name
Version: $version
Architecture: $arch
Maintainer: Swack Tools <support@users.noreply.github.com>
Depends: nodejs (>= 22)
Description: AIO CRW desktop setup. Run $name-setup as your own user.
CONTROL
dpkg-deb --root-owner-group --build pkg "out/$name-$version-$arch.deb"
cat > setup.spec <<SPEC
Name: $name
Version: $version
Release: 1
Summary: AIO CRW desktop setup
License: AGPL-3.0-or-later
Requires: nodejs >= 22
AutoReqProv: no
%description
Run $name-setup as your own user.
%install
mkdir -p %{buildroot}
cp -a "$PWD/pkg/usr" %{buildroot}/
%files
/usr/lib/$name
/usr/bin/$name-setup
SPEC
rpmbuild --define "_topdir $PWD/rpm" -bb setup.spec
cp rpm/RPMS/"$cpu"/*.rpm out/
dpkg-deb -x out/*.deb check
test -x "check/usr/bin/$name-setup"
rpm -qpl out/*.rpm | grep -Fx "/usr/bin/$name-setup"
