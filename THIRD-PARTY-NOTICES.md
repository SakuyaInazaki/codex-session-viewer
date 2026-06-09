# Third-Party Notices

This project bundles third-party open-source code. Their licenses and copyright
notices are reproduced below as required.

---

## ShuffleText

The "instrument boot-up" decode/scramble text effect is powered by **ShuffleText**,
whose source is vendored inline in [`index.html`](./index.html) to keep this project
a single, dependency-free, offline-capable file.

- Project: https://github.com/ics-ikeda/shuffle-text
- Author: IKEDA Yasunobu (clockmaker) — http://clockmaker.jp/blog
- License: MIT

```
The MIT License

ShuffleText by IKEDA Yasunobu. Feb 3, 2012
Visit http://clockmaker.jp/blog for documentation, updates and examples.

Copyright (c) 2012-2025 IKEDA Yasunobu

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

---

## Noto Emoji (animated)

The User Emotion Layer renders animated emoji served at runtime from Google's
Noto Emoji CDN (`fonts.gstatic.com`). No emoji assets are bundled in this repo;
they are fetched on demand. Noto Emoji is licensed under the SIL Open Font
License 1.1. See https://github.com/googlefonts/noto-emoji.

## Fonts (loaded at runtime)

`Oxanium` and `IBM Plex Mono` are loaded from Google Fonts at runtime and are not
bundled. Both are licensed under the SIL Open Font License 1.1.
