# -*- coding: utf-8 -*-
"""Default model selection (DeepSeek Flash) and default thinking effort (Max)."""
import re
from pathlib import Path

import config

ROOT = Path(__file__).resolve().parents[1]


def test_backend_defaults_are_flash_with_max_reasoning():
    assert config.DEFAULT_BACKEND == "deepseek"
    assert config.DEEPSEEK_MODEL == "deepseek-flash"
    assert config.BACKENDS["deepseek"]["model"] == "deepseek-flash"
    assert config.DEEPSEEK_REASONING_EFFORT == "max"
    assert config.BACKENDS["deepseek"]["reasoning_effort"] == "max"
    assert config.BACKENDS["deepseek-v4-pro"]["reasoning_effort"] == "max"


def test_effort_normalization_defaults_to_max_but_keeps_explicit_levels_and_aliases():
    for missing in (None, "", "   ", "unknown"):
        assert config.normalize_reasoning_effort(missing) == "max"
    assert config.normalize_reasoning_effort("", default="low") == "low"
    assert config.normalize_reasoning_effort("minimal") == "low"
    assert config.normalize_reasoning_effort("medium") == "high"
    assert config.normalize_reasoning_effort("xhigh") == "high"
    assert config.normalize_reasoning_effort("ultra") == "max"
    assert config.normalize_reasoning_effort("low") == "low"
    assert config.normalize_reasoning_effort("high") == "high"
    assert config.normalize_reasoning_effort("max") == "max"


def test_frontend_model_defaults_and_initial_selectors_are_flash_and_max():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    block = re.search(r"const MODEL_DEFAULTS = \{(.*?)\n  \};", html, re.S)
    assert block
    assert len(re.findall(r'enable_thinking: true, reasoning_effort: "max"', block.group(1))) == 3
    assert 'reasoning_effort: "high"' not in block.group(1)
    assert '<option value="deepseek" selected>DeepSeek Flash</option>' in html
    assert '<option value="max" selected data-i18n="settings.effort.max">Max</option>' in html
    assert 'return "max"; // missing / unknown falls back to the default Max effort' in html
