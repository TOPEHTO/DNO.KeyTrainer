Name: dno-keytrainer
Version: 0.2.1
Release: 1
Summary: Offline touch typing tutor for Russian-speaking classrooms
License: GPL-3.0-or-later
Source0: %{name}-%{version}.tar.gz
BuildArch: noarch
Requires: /usr/bin/python3
Requires: python3dist(pyqt5)
Requires: python3dist(paramiko)

%description
A native Russian-language typing tutor with local profiles, SQLite history,
finger guidance, exercises and classroom assignments.

%prep
%setup -q

%build

%install
mkdir -p %{buildroot}%{_datadir}/%{name}
cp -a keytrainer %{buildroot}%{_datadir}/%{name}/
install -Dm755 packaging/dno-keytrainer %{buildroot}%{_bindir}/%{name}
install -Dm644 packaging/dno-keytrainer.desktop %{buildroot}%{_datadir}/applications/%{name}.desktop
install -Dm644 keytrainer/icon.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/%{name}.svg

%files
%license LICENSE
%doc README.md PROJECT_STATUS.md TEST_REPORT.md THIRD_PARTY_NOTICES.md docs
%{_bindir}/%{name}
%{_datadir}/%{name}/
%{_datadir}/applications/%{name}.desktop
%{_datadir}/icons/hicolor/scalable/apps/%{name}.svg
