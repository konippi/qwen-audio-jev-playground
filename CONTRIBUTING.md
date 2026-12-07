# Contributing

Thanks for your interest in contributing! Bug reports, ideas and pull requests are all welcome.

## Development setup

Install the tools under [Requirements](README.md#requirements), then set up the project.

```sh
git clone --recurse-submodules https://github.com/konippi/qwen-audio-jev-playground.git && cd qwen-audio-jev-playground
make install        # host environment and git hooks
make docker-build   # inference container, rerun after code changes
```

## Commands

```sh
make test                 # unit tests, no Docker, microphone or weights
make test-snapshot-update # rewrite the screen snapshots after an intended change
make test-integration     # the real microphone, installed command and image, without the model
make test-e2e             # the playground with the real model
make coverage             # unit tests with branch coverage
make lint                 # ruff, ty, typos, zizmor and file checks through prek
make mutation-test        # mutation testing with mutmut, which needs Rust on an Intel Mac
```

## Guidelines

- The unit tests compare each screen with a stored snapshot. After an intended change to a screen, run `make test-snapshot-update` and commit the new snapshots.
- The integration and end-to-end tests refuse to run against an image older than the checkout. Run `make docker-build` first.
- Branch coverage of the unit tests must stay at or above 95 percent.
- `third_party/qwen-audio-jev` is a pinned git submodule. Changes to the SDK belong [upstream](https://github.com/QwenAudio/Qwen-Audio-Jev).
- Do not add audio files to the repository. The tests use the example clips of the SDK.

## Pull requests

1. Fork the repository and create a branch from `main`.
2. Make your change and cover it with tests.
3. Run `make lint` and `make test`.
4. Open a pull request that says what changed and why.

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
