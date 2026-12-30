# Data from others

**Publication times and hashes** (`src/not_before/archive.txt.gz`): facts from the public registries
[registry.npmjs.org](https://registry.npmjs.org) and [pypi.org](https://pypi.org), fetched with `tools/print_archive.py`. No code of any
package is included.

**The demo** (`src/not_before/demo.json.gz`): commit times, parents and lockfile lines of
[json-up](https://github.com/Nano-Collective/json-up) at commit `9176adf88b1a56bac54047df13627c6d2521a13e`, made with
`tools/make_demo.py`. No names and no messages are included.

**The recorded runs** (`results/runs.jsonl.gz`): the AI agents read files of ten projects, so their recordings hold pieces of them:
[json-up](https://github.com/Nano-Collective/json-up) (Copyright (c) 2025 Nano Collective),
[HA-Fake-Devices](https://github.com/andrew-codechimp/HA-Fake-Devices) (Copyright (c) 2026 Andrew Jackson),
[zod-aot](https://github.com/wakita181009/zod-aot) (Copyright (c) 2026 wakita181009),
[pi-powerbar](https://github.com/juanibiapina/pi-powerbar) (Copyright (c) 2026 Juan Ibiapina),
[mealie-mcp-server](https://github.com/timo-reymann/mealie-mcp-server) (Copyright (c) 2026 Timo Reymann),
[agent-autoloop](https://github.com/KKKKhazix/agent-autoloop) (Copyright (c) 2026 数字生命卡兹克),
[agy-fast](https://github.com/INK-Q/agy-fast) (Copyright (c) 2026 agy-fast contributors),
[laravel/go](https://github.com/laravel/go) (Copyright (c) Laravel Holdings Inc.),
[dsh-media-desk](https://github.com/woniuniuniu/dsh-media-desk) (Copyright (c) 2026 woniuniuniu (蜗牛的科技笔记)),
[open-intelligent-ui](https://github.com/wzc520pyfm/open-intelligent-ui) (Copyright (c) 2026 Open Intelligent UI contributors).
open-intelligent-ui also holds files generated from UI SDK (Copyright 2026 Vercel, Inc., Apache License 2.0); recording f005 shows three
shortened lines of one of them. We changed the dates in copies of these projects for the experiment. The real projects have honest dates, as far as we can see.

All ten are under the MIT licence:

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the
> "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish,
> distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to
> the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
> MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR
> ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
> SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

**Numbers about 60 other public projects** (`results/projects.jsonl.gz`): commit times, parent numbers and which known package file a
commit brought in. No names of people, no messages, no code.
