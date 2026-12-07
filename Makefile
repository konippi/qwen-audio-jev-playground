-include .env

TASK ?= emotion
IMAGE := qwen-audio-jev-playground:$(shell uv version --short --color never)
DIGEST_LABEL := qwen-audio-jev-playground.source-digest
SOURCE_DIGEST = $$(find Dockerfile .dockerignore pyproject.toml uv.lock src third_party/qwen-audio-jev -type f \
  -not -name .git -not -name .DS_Store -not -path '*/__pycache__/*' -print0 \
  | LC_ALL=C sort -z | xargs -0 shasum -a 256 | shasum -a 256 | cut -d ' ' -f 1)
UV_CONFIG ?= $(HOME)/.config/uv/uv.toml
export CPUS MEMORY LOG_LEVEL

.PHONY: install docker-build image-current downloads playground test test-snapshot-update test-integration test-e2e coverage lint mutation-test

install:
	uv sync --locked
	uv run --locked prek install

docker-build:
	docker build -t $(IMAGE) \
	  $$(test -f $(UV_CONFIG) && echo --secret id=uv_config,src=$(UV_CONFIG)) \
	  --build-arg GIT_COMMIT=$$(git rev-parse --verify -q HEAD || echo unknown) \
	  --build-arg SOURCE_DIGEST=$(SOURCE_DIGEST) \
	  --build-arg SOURCE_URL=$$(git remote get-url origin 2>/dev/null | sed -E 's#//[^@/]+@#//#') \
	  .

image-current:
	@test "$$(docker image inspect --format '{{index .Config.Labels "$(DIGEST_LABEL)"}}' $(IMAGE) 2>/dev/null)" = "$(SOURCE_DIGEST)" \
	  || { echo "$(IMAGE) is missing or older than this checkout. Run make docker-build." >&2; exit 1; }

downloads:
	uv run --locked python -c 'from qwen_audio_jev_playground import examples, log, weights; log.configure("info"); examples.ensure(); weights.ensure()'

playground: image-current
	@uv run --locked qwen-audio-jev-playground --task $(TASK) $(if $(DEVICE),--device "$(DEVICE)")

test:
	uv run --locked pytest

test-snapshot-update:
	uv run --locked pytest tests/unit/tui/test_snapshots.py --snapshot-update

test-integration: image-current
	uv run --locked pytest tests/integration

test-e2e: image-current
	uv run --locked pytest tests/e2e

coverage:
	uv run --locked coverage run -m pytest
	uv run --locked coverage combine
	uv run --locked coverage report

lint:
	uv run --locked prek run --all-files

mutation-test:
	rm -rf mutants
	uv run --locked --group mutation-test mutmut run
	uv run --locked --group mutation-test mutmut results
