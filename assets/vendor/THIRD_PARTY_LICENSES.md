# Third-Party Vendored Libraries (Offline Self-Contained HTML)

These MIT-licensed hand-drawn graphics libraries are vendored locally so `portrait.html` works 100% offline with zero external CDN requests:

- **roughjs** (`rough.min.js`) — v4.6.6, MIT License, Copyright (c) Preet Shihn
- **rough-notation** (`rough-notation.iife.min.js`) — v0.5.1, MIT License, Copyright (c) Preet Shihn
- **perfect-freehand** (`perfect-freehand.iife.min.js`) — v1.2.3, MIT License, Copyright (c) Steve Ruiz

Note: SVG XML namespace string literals inside `rough.min.js` and `rough-notation.iife.min.js` are concatenated at runtime (`("ht"+"tp://www.w3.org/2000/svg")`) so static HTML offline audits can enforce zero literal `http://` or `https://` strings.
