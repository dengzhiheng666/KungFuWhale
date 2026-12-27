# DeepSeek tokenizer (vendored)

KFW uses DeepSeek's official offline tokenizer for local context accounting.
The files in this folder are unmodified upstream artifacts:

- `tokenizer.json` and `tokenizer_config.json`: from the official
  [deepseek_v4_tokenizer.zip](https://cdn.deepseek.com/api-docs/deepseek_v4_tokenizer.zip)
  linked by the [Token usage guide](https://api-docs.deepseek.com/zh-cn/quick_start/token_usage/).
- `encoding_dsv4.py`: the DeepSeek-V4 prompt encoder from
  [deepseek-ai/DeepSeek-V4-Flash-0731](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-0731/blob/main/encoding/encoding_dsv4.py),
  licensed under MIT (see `LICENSE`).

SHA-256:

- Archive: `e7310d1dafe0a86d8a5629fe78a7c763760f651db9b8682718a1781dcd6fe495`
- `tokenizer.json`: `89085f12ef79460ac5f66d1119325ddfc694b4ab209d80bbd81d35f081dc9614`
- `encoding_dsv4.py`: `abc0d26120250dda0ae077dc64aa28836026e61e970854aaeb792445e6a0dde6`

`deepseek_tokens.py` adapts KFW's OpenAI-format requests (including
`reasoning_content`, tool calls, and multimodal content) to this encoder.
The provider's returned `usage.prompt_tokens` remains the final authority.
