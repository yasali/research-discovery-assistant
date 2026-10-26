"""Read-only pinned tokenizer reuse; a schema guard is conservative, not universal token parity."""

import hashlib
import json
from importlib.metadata import version
from pathlib import Path
from typing import Any

from jinja2.sandbox import ImmutableSandboxedEnvironment
from tokenizers import Tokenizer

from research_assistant.acquisition import read_regular
from research_assistant.adapters.model import ModelError
from research_assistant.contracts import text_sha256


class QwenCounter:
    exact = False

    def __init__(self, data_dir: Path, profile_path: Path) -> None:
        try:
            self.profile: dict[str, Any] = json.loads(read_regular(profile_path, 65_536))
            tokenizer = self.profile["tokenizer"]
            if (
                tokenizer["implementation"] != "tokenizers"
                or tokenizer["implementation_version"] != version("tokenizers")
                or self.profile["profile_version"] != "qwen-local-v1"
            ):
                raise ValueError("tokenizer profile")
            self.profile_hash = text_sha256(json.dumps(self.profile, sort_keys=True))
            self.runtime_version: str = self.profile["runtime_version"]
            self.template_hash: str = self.profile["ollama_template_sha256"]
            self.model_tag: str = self.profile["model_tag"]
            self.expected_digest: str = self.profile["expected_digest"]
            self._assets: list[tuple[Path, str, int]] = []
            assets = tokenizer["assets"]
            if set(assets) != {"tokenizer.json", "tokenizer_config.json", "config.json", "LICENSE"}:
                raise ValueError("asset inventory")
            contents = {}
            for name, item in assets.items():
                relative = Path(item["path"])
                if (
                    relative.parts[:2] != ("data", "models")
                    or ".." in relative.parts
                    or relative.name != name
                ):
                    raise ValueError("asset path")
                path = (data_dir / relative.relative_to("data")).resolve()
                if not path.is_relative_to(data_dir.resolve()):
                    raise ValueError("asset outside configured data")
                contents[name] = read_regular(path, 20 * 1024 * 1024)
                if (
                    len(contents[name]) != item["bytes"]
                    or hashlib.sha256(contents[name]).hexdigest() != item["sha256"]
                ):
                    raise ValueError("asset hash")
                self._assets.append((path, item["sha256"], item["bytes"]))
            config = json.loads(contents["tokenizer_config.json"])
            template = config["chat_template"]
            if (
                text_sha256(template) != tokenizer["chat_template_sha256"]
                or config.get("add_bos_token") is not False
            ):
                raise ValueError("template identity")
            self.tokenizer = Tokenizer.from_str(contents["tokenizer.json"].decode())
            if self.tokenizer.get_vocab_size() != tokenizer["vocabulary_size"]:
                raise ValueError("vocabulary identity")
            rendered = ImmutableSandboxedEnvironment(autoescape=False).from_string(template)
            for text in ("Public protocol probe", "Unicode café 🧪 and quoted text"):
                messages = [
                    {"role": "system", "content": "Public instructions"},
                    {"role": "user", "content": text},
                ]
                if rendered.render(
                    messages=messages, tools=[], add_generation_prompt=True, enable_thinking=False
                ) != self.frame(messages):
                    raise ValueError("two-message template convention")
            self.name = "qwen3_chatml_schema_guard:" + assets["tokenizer.json"]["sha256"][:16]
        except Exception:
            raise ModelError("tokenizer_unavailable_or_changed") from None

    @staticmethod
    def frame(messages: list[dict[str, str]]) -> str:
        if len(messages) != 2 or [item.get("role") for item in messages] != ["system", "user"]:
            raise ModelError("unsupported_prompt_shape")
        if any(
            "<|im_start|>" in item["content"] or "<|im_end|>" in item["content"]
            for item in messages
        ):
            raise ModelError("unsafe_prompt_control_token")
        return (
            f"<|im_start|>system\n{messages[0]['content']}<|im_end|>\n"
            f"<|im_start|>user\n{messages[1]['content']}<|im_end|>\n<|im_start|>assistant\n"
        )

    def count(self, wire_json: str) -> int:
        try:
            body = json.loads(wire_json)
            if body.get("model") != self.model_tag or body.get("think") is not False:
                raise ValueError("model prompt identity")
            framed = self.frame(body["messages"])
            schema = json.dumps(body["format"], ensure_ascii=False, sort_keys=True)
            return (
                len(self.tokenizer.encode(framed, add_special_tokens=False).ids)
                + len(self.tokenizer.encode(schema, add_special_tokens=False).ids)
                + 64
            )
        except (ValueError, TypeError, KeyError):
            raise ModelError("invalid_tokenizer_request") from None

    def validate_assets(self) -> None:
        for path, digest, size in self._assets:
            raw = read_regular(path, 20 * 1024 * 1024)
            if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
                raise ModelError("tokenizer_unavailable_or_changed")
