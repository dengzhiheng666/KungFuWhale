# Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by
[SignPath Foundation](https://signpath.org).

## Scope

This policy covers the Windows artifacts published by the Kung Fu Whale project:

- `KungFuWhale.exe` — the tray launcher
- `KungFuWhale-Setup-<version>.exe` — the installer

The launcher is signed first, embedded into the installer payload, and the resulting installer is
signed separately.

## Build provenance

- Canonical source and downloads: <https://gitee.com/zhihengdeng/kungfu-whale>
- Public build mirror: <https://github.com/dengzhiheng666/KungFuWhale>
- Builds are produced from tagged source by the GitHub Actions workflow in
  `.github/workflows/build-installer.yml`; signing requests are submitted from that workflow.
- Local build and signing options are documented in
  [installer/README.md](installer/README.md#code-signing-required-for-smart-app-control).
- The project is licensed under Apache-2.0. It does not contain proprietary components or malware.

## Team roles

The project is currently maintained by a single maintainer:

- **Committers / reviewers:** [@dengzhiheng666](https://github.com/dengzhiheng666) on GitHub and
  [zhihengdeng](https://gitee.com/zhihengdeng) on Gitee. External pull requests are reviewed by the
  maintainer before merge.
- **Approvers:** [@dengzhiheng666](https://github.com/dengzhiheng666). Every code-signing request is
  manually approved; there is no unattended release signing.

Multi-factor authentication is required for the maintainer's GitHub, Gitee and SignPath accounts.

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
3. Manual approval in SignPath.
4. Publication of the signed installer, checksum and update manifest.

## Contact

Issues: <https://github.com/dengzhiheng666/KungFuWhale/issues>  
Security/privacy concerns: use the same issue tracker and mark the report as security-related.
