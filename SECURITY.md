# Security Policy

## Reporting a vulnerability

Please do not open a public issue for a security vulnerability. Report it privately through [GitHub Security Advisories](https://github.com/konippi/qwen-audio-jev-playground/security/advisories/new).

## Supported versions

Security fixes are made only on the latest version.

## Security model

The playground runs a model whose code and weights come from third parties, so it treats both as untrusted.

- Inference runs in a container with no network, a read-only filesystem, no capabilities and no new privileges.
- The weights, the example clips and your recordings are mounted into the container read-only.
- The weights and the example clips are downloaded from pinned revisions and verified against SHA-256 digests before use.
- The process on the host never imports the SDK or loads the weights.

A way for the model, the SDK or a crafted audio file to escape the container, reach the network or write to the host is a vulnerability in this project. Vulnerabilities in the SDK or the model itself belong [upstream](https://github.com/QwenAudio/Qwen-Audio-Jev).
