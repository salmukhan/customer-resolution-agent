# Third-party notices

This repository includes data and code from the projects below. Each stays under its own license.

## τ²-bench

- Source: https://github.com/sierra-research/tau2-bench, tag [`v2.0.0`](https://github.com/sierra-research/tau2-bench/tree/v2.0.0)
- License: MIT
- Data, unmodified: `db.json`, `policy.md`, `tasks.json` and `split_tasks.json` in `data/tau_retail/`
- Code, modified: `retail/models.py` (from `src/tau2/domains/retail/data_model.py`) and `retail/tools.py` (from `src/tau2/domains/retail/tools.py`)

```text
MIT License

Copyright (c) 2025 Sierra Research

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Bitext customer support dataset

- Source: https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset, by Bitext
- License: Community Data License Agreement – Sharing, Version 1.0 (CDLA-Sharing-1.0): https://cdla.dev/sharing-1-0/
- File: `data/bitext_sample.jsonl`
- Changes: a random sample of 297 rows (11 for each of the 27 intents), with only the `instruction`, `category` and `intent` columns kept

The sample is shared under the same license, CDLA-Sharing-1.0.

## Help-center corpus

Derived from the τ²-bench retail data above (MIT). `corpus/build_corpus.py` builds it from the sections of `policy.md` and the products in `db.json`.
