<h1 align="center">Qwen-Audio-Jev Playground</h1>

<p align="center">
  A terminal playground for <a href="https://huggingface.co/FunAudioLLM/Qwen-Audio-3.1-Jev-Tiny">Qwen-Audio-3.1-Jev-Tiny</a>.
  <br>
  Hold Space, talk, and watch the model answer 28 audio tasks, from emotion to sarcasm, on your Mac.
</p>

<p align="center">
  <a href="https://github.com/konippi/qwen-audio-jev-playground/actions/workflows/ci.yml"><img src="https://github.com/konippi/qwen-audio-jev-playground/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/python/required-version-toml?tomlFilePath=https://raw.githubusercontent.com/konippi/qwen-audio-jev-playground/main/pyproject.toml" alt="Python version">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
</p>

<p align="center">
  <img src="assets/playground.gif" alt="The playground recording a CREMA-D clip and answering the emotion task" width="800">
</p>

## Requirements

- A Mac. Linux is untested and also needs PortAudio, which is `libportaudio2` on Debian and Ubuntu
- [Docker](https://docs.docker.com/get-started/get-docker/) with at least 6 GB of memory
- [uv](https://docs.astral.sh/uv/getting-started/installation/)

The model runs on the CPU in a container, so no GPU is needed.

## Quick start

```sh
git clone --recurse-submodules https://github.com/konippi/qwen-audio-jev-playground.git && cd qwen-audio-jev-playground
make install        # host environment and git hooks
make docker-build   # inference container, rerun after code changes
make playground     # downloads the weights (1.8 GB) on first run
```

To start with another task or microphone, pass `TASK` and `DEVICE`.

```sh
make playground TASK=sarcasm DEVICE="MacBook Pro Microphone"
```

To change the container's CPU and memory limits, copy `.env.example` to `.env`.

## Tasks

The playground offers the tasks in the SDK's [catalog](https://github.com/QwenAudio/Qwen-Audio-Jev/blob/HEAD/examples/tasks/catalog.json) that one recording can answer.

| Answer | Tasks |
|---|---|
| Choice picks one label | `audio_qa` `speech_understanding` `intent` `dialect` `instrument` `scene` `non_speech_sound` `emotion` `urban_sound` `speaker_gender` `speech_command` `language` `speaker_age` |
| Noul gives the probability of yes | `yes_no_qa` `turn_completion` `sarcasm` `synthetic_speech` `speech_activity` `speech_overlap` |
| Score rates on a scale | `quality` `noisiness` `discontinuity` `coloration` `loudness` `pronunciation_accuracy` `fluency` `prosody` `intelligibility` |

Press `n` to write your own question, which is saved on your machine. For example, choose **Choice**, ask `Which type of sound is most prominent?` and give the options `Human speech, Music, Background noise`.

<p align="center">
  <img src="assets/new-question.png" alt="The new question form filled in with a choice question about the most prominent type of sound" width="800">
</p>

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup and commands, and follow the [Code of Conduct](CODE_OF_CONDUCT.md). To report a vulnerability, see [SECURITY.md](SECURITY.md).

## License

| Component | License |
|---|---|
| This repository | [MIT](LICENSE) |
| [Qwen-Audio-Jev](https://github.com/QwenAudio/Qwen-Audio-Jev) SDK, a git submodule | [MIT](https://github.com/QwenAudio/Qwen-Audio-Jev/blob/HEAD/LICENSE) |
| Example clips in the SDK | [Per dataset](https://github.com/QwenAudio/Qwen-Audio-Jev/blob/HEAD/examples/AUDIO_ATTRIBUTION.md), some non-commercial |
| [Model weights](https://huggingface.co/FunAudioLLM/Qwen-Audio-3.1-Jev-Tiny), downloaded on first use | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), non-commercial |
