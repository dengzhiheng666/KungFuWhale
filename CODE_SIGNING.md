# Code signing

## Current status

The Kung Fu Whale project is not currently enrolled in the SignPath Foundation program and does not
use a code-signing certificate for published builds. All Windows artifacts published by the project
are **unsigned**:

- `KungFuWhale.exe` — the tray launcher
- `KungFuWhale-Setup-<version>.exe` — the installer

Windows Smart App Control may block unsigned installers, and Microsoft SmartScreen may show a
warning. See [installer/README.md](installer/README.md#troubleshooting) for workarounds and
[installer/README.md](installer/README.md#code-signing-required-for-smart-app-control) for local
signing options with a certificate you supply.

If the project obtains a code-signing certificate or is accepted into a signing program, this
document will be updated with the provider, certificate, roles and approval process before any
signed artifact is published.

## Scope

When code signing is enabled, it will cover the Windows artifacts published by the Kung Fu Whale
project:

- `KungFuWhale.exe` — the tray launcher
- `KungFuWhale-Setup-<version>.exe` — the installer

The launcher will be signed first, embedded into the installer payload, and the resulting installer
signed separately.

## Build provenance

- Canonical source and downloads: <https://gitee.com/zhihengdeng/kungfu-whale>
- Public build mirror: <https://github.com/dengzhiheng666/KungFuWhale>
- Builds are produced from tagged source by the GitHub Actions workflow in
  `.github/workflows/build-installer.yml`; this workflow currently builds an unsigned installer.
- Local build and signing options are documented in
  [installer/README.md](installer/README.md#code-signing-required-for-smart-app-control).
- The project is licensed under Apache-2.0. It does not contain proprietary components or malware.

## Roles

The project is currently maintained by a single maintainer:

- **Committers / reviewers:** [@dengzhiheng666](https://github.com/dengzhiheng666) on GitHub and
  [zhihengdeng](https://gitee.com/zhihengdeng) on Gitee. External pull requests are reviewed by the
  maintainer before merge.
- **Release approver:** [@dengzhiheng666](https://github.com/dengzhiheng666). Every release is
  approved manually by the maintainer.

Multi-factor authentication is required for the maintainer's GitHub and Gitee accounts. No
code-signing requests or approvals are currently in effect.

## Privacy and system changes

- Privacy policy: [PRIVACY.md](PRIVACY.md)
- The application runs locally on `127.0.0.1` and does not include telemetry.
- Data is sent to configured third-party AI/voice/search services only when the user invokes those
  features.
- The installer creates shortcuts and an uninstall entry, and grants the installing user write
  access to the app data folder. The uninstaller is included.

## Release approval

Every release requires:

1. A tagged commit on the build mirror.
2. A successful GitHub Actions build from that tag.
3. Publication of the installer, checksum and update manifest.

Code signing is not part of the current release process. If signing is enabled later, the provider,
roles and approval steps will be documented here before the first signed release.

## Contact

Issues: <https://github.com/dengzhiheng666/KungFuWhale/issues>  
Security/privacy concerns: use the same issue tracker and mark the report as security-related.
