"""Static analysis and opt-in bundling of trusted, user-owned HTML assets.

No networking, no HTML execution. This deliberately supports a small subset of
HTML and CSS. It is neither a security scanner nor a JavaScript build system.
"""
from __future__ import annotations

import base64
import html
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


def read_utf8(path: Path) -> str:
    # Preserve CRLF and literal escape sequences, remove only a UTF-8 BOM.
    return path.read_bytes().decode("utf-8-sig")


MIME = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml", ".webp": "image/webp", ".gif": "image/gif",
    ".avif": "image/avif", ".ico": "image/x-icon",
    ".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg",
    ".mp4": "video/mp4", ".webm": "video/webm", ".vtt": "text/vtt",
    ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf",
    ".otf": "font/otf",
}

JS_CHECKS = [
    (r"\b(?:fetch\s*\(|XMLHttpRequest\b|WebSocket\b|EventSource\b|sendBeacon\b)",
     "REQUEST", "Use embedded data. Check each network or fetch dependency."),
    (r"\bcreateObjectURL\s*\(", "BLOB_URL", "Prefer a tested data URI or createImageBitmap(blob)."),
    (r"\b(?:Worker|SharedWorker)\s*\(|\bserviceWorker\b", "WORKER", "Supply a main-thread alternative."),
    (r"\b(?:indexedDB|caches)\b", "DB", "Provide an in-memory fallback."),
    (r"\b(?:localStorage|sessionStorage|BroadcastChannel)\b", "STATE", "Do not assume persistence or cross-object sharing."),
    (r"\b(?:Office|Excel|Word|PowerPoint)\s*[?.]", "HOST", "No Office object bridge was found in the test block."),
    (r"\b(?:window|document|globalThis)\s*\.\s*onload\b|(?<![\w.])(?:(?:window|globalThis|document)\s*\.\s*)?addEventListener\s*\(\s*['\"]load['\"]",
     "ONLOAD", "Prefer an end-of-body init function with a readyState guard."),
    (r"\bcurrentScript\b", "SCRIPT_ID", "Do not rely on the original script element ID."),
    (r"\bimport\s*[(]|(?:^|[;\n])\s*(?:import|export)\b[^;\n]*['\"]", "IMPORT", "Bundle dependencies before packaging."),
    (r"\b(?:clipboard|showOpenFilePicker|showSaveFilePicker|requestFullscreen|getUserMedia)\b",
     "PERMISSION", "Presence does not establish permission or successful use."),
    (r"['\"](?:wheel|keydown|keyup)['\"]", "INPUT", "Offer on-screen buttons and listen to input events."),
    (r"\b(?:parent|top)\s*\.|\bpostMessage\s*\(", "CONTEXT", "Test messaging only within an authorized context."),
]
CSS_URL = re.compile(r"""url\(\s*(?:(["'])(.*?)\1|([^"'()]*?))\s*\)""", re.I | re.S)
ASSET_ATTRS = {
    "img": ("src",), "input": ("src",), "audio": ("src",), "video": ("src", "poster"),
    "source": ("src",), "track": ("src",), "image": ("href", "xlink:href"),
}


def standalone(url):
    return not url or url.startswith("#") or url.lower().startswith("data:")


def safe_local(root, base, url, extensions):
    """Resolve one local URL under the source tree, checking the canonical path."""
    parts = urlsplit(url.strip())
    path = unquote(parts.path, encoding="utf-8", errors="strict")
    if (parts.scheme or parts.netloc or not path or path.startswith(("/", "\\"))
            or ":" in path or "\\" in path or "\x00" in path or Path(path).is_absolute()):
        raise ValueError("Expected a relative local URL under the HTML folder")
    target = (base / path).resolve(strict=True)
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError("Asset must be a regular file inside the HTML folder")
    if target.suffix.lower() not in extensions:
        raise ValueError("Asset extension not supported for this element: " + target.suffix)
    return target, parts.fragment


class Source(HTMLParser):
    VOID = set("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self, text, root, bundle):
        super().__init__(convert_charrefs=False)
        self.text, self.root, self.bundle = text, root, bundle
        self.stack, self.edits, self.warnings, self.assets = [], [], [], set()
        self.lines = [0] + [m.end() for m in re.finditer("\n", text)]

    def note(self, code, message):
        item = {"line": self.getpos()[0], "code": code, "message": message}
        if item not in self.warnings:
            self.warnings.append(item)

    def reject_or_note(self, code, message):
        if self.bundle:
            raise ValueError(f"line {self.getpos()[0]} [{code}] {message}")
        self.note(code, message)

    def replace(self, old, new):
        if old == new:
            return
        line, col = self.getpos()
        start = self.lines[line-1] + col
        if self.text[start:start+len(old)] != old:
            raise ValueError("Unsupported source offsets")
        self.edits.append((start, start+len(old), new))

    def asset_file(self, url, base, extensions):
        path, fragment = safe_local(self.root, base, url, extensions)
        self.assets.add(path.relative_to(self.root).as_posix())
        return path, fragment

    def data_uri(self, url, base):
        url = url.strip()
        if standalone(url):
            return url
        if not self.bundle:
            self.note("ASSET", "Linked media or font. Use a local data URI or run --bundle.")
            return url
        path, fragment = self.asset_file(url, base, MIME)
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        if fragment and not re.fullmatch(r"[-\w.]+", fragment):
            raise ValueError("Unsupported resource fragment")
        return "data:" + MIME[path.suffix.lower()] + ";base64," + data + ("#"+fragment if fragment else "")

    def css(self, css, base):
        if re.search(r"@import\b|(?:-webkit-)?image-set\s*\(", css, re.I):
            self.reject_or_note("CSS_IMPORT", "Flatten CSS imports or image-set references first.")
        if re.search(r"@font-face\b",css,re.I):
            self.note("FONT", "Data URL font loading failed in this Office build. Try a system font or test FontFace with owned font bytes.")
        def sub(m):
            url = (m[2] if m[1] else m[3]).strip()
            if standalone(url):
                return m[0]
            data = self.data_uri(url, base)
            return 'url("' + data + '")' if self.bundle else m[0]
        if self.bundle and len(CSS_URL.findall(css)) != len(re.findall(r"\burl\s*\(", css, re.I)):
            raise ValueError("Unsupported CSS url syntax")
        return CSS_URL.sub(sub, css)

    def js(self, code):
        for pattern, name, message in JS_CHECKS:
            if re.search(pattern, code):
                self.note(name, message)

    def handle_starttag(self, tag, attrs):
        raw = self.get_starttag_text()
        parent = self.stack[-1] if self.stack else ""
        if tag not in self.VOID and not raw.endswith("/>"):
            self.stack.append(tag)
        d = dict(attrs)
        if len(attrs) != len(d) and self.bundle:
            raise ValueError("Remove duplicate HTML attributes before bundling")
        original = d.copy()
        def render(name, attr):
            return "<" + name + "".join(" "+k if v is None else ' '+k+'="'+html.escape(v,quote=True)+'"'
                                       for k,v in attr.items()) + ("/>" if raw.endswith("/>") else ">")
        if tag == "body" and "onload" in d:
            self.note("ONLOAD", "body onload was not observed. Use explicit initialization.")
        if tag == "base" and "href" in d:
            self.reject_or_note("BASE", "Remove base href and use relative local paths.")
        if tag in ("iframe", "object", "embed", "frame") or "srcdoc" in d:
            self.reject_or_note("FRAME", "Nested documents are outside the bundler's scope.")
        if tag == "form" and d.get("action"):
            self.note("FORM", "Use local event handlers. Form submission was not tested.")
        if tag == "meta" and (d.get("http-equiv") or "").lower() in ("refresh","content-security-policy"):
            self.reject_or_note("META", "Review page navigation and security policy manually.")
        if d.get("srcset"):
            self.reject_or_note("SRCSET", "Use one src instead of srcset for bundling.")
        if tag in ("audio", "video") and "autoplay" in d:
            self.note("AUTOPLAY", "Offer a play control that runs on a user gesture.")
        if tag == "input" and (d.get("type") or "").lower()=="file":
            self.note("PERMISSION", "Interactive file selection requires a separate test.")
        if tag == "script":
            kind=(d.get("type") or "").strip().lower()
            if "json" in kind and parent in ("", "body", "head", "html"):
                self.note("TOP_JSON", "Wrap this data script in a hidden div. Check assets/lifecycle.html.")
            if d.get("src"):
                src=d["src"].strip()
                if not self.bundle:
                    self.note("SCRIPT_SRC", "Put classic code in an inline script.")
                else:
                    if (kind not in ("", "text/javascript", "application/javascript")
                            or any(k in d for k in ("async","defer","integrity","nomodule","crossorigin"))
                            or raw.endswith("/>")):
                        raise ValueError("Only synchronous classic script src is supported. Pre-bundle deferred or module JS.")
                    path,_ = self.asset_file(src, self.root, {".js"})
                    code=read_utf8(path)
                    if re.search(r"</script\b", code, re.I):
                        raise ValueError("Unsafe inline script terminator. Escape it in the JS source.")
                    if not re.match(r"\s*</script\s*>", self.text[self.lines[self.getpos()[0]-1]+self.getpos()[1]+len(raw):], re.I):
                        raise ValueError("Expected an empty external script element")
                    self.js(code)
                    del d["src"]
                    self.replace(raw, render("script",d)+"\n"+code+"\n")
                    return
        if tag=="link" and d.get("href"):
            rel=(d.get("rel") or "").lower().split()
            if rel==["stylesheet"]:
                if not self.bundle:
                    self.note("STYLESHEET", "Use an inline style element.")
                    return
                if any(k in d for k in ("integrity","crossorigin","disabled")):
                    raise ValueError("Cannot safely inline this stylesheet. Check its link attributes.")
                path,_ = self.asset_file(d["href"],self.root,{".css"})
                css = self.css(read_utf8(path),path.parent)
                if re.search(r"</style\b",css,re.I):
                    raise ValueError("Unsafe inline style terminator")
                att = {k:v for k,v in d.items() if k not in ("href","rel","type")}
                self.replace(raw,render("style",att).removesuffix("/>").rstrip(">")+">\n"+css+"\n</style>")
                return
            elif "icon" in rel:
                d["href"]=self.data_uri(d["href"],self.root)
            else:
                self.reject_or_note("LINK", "Review non-stylesheet link elements manually.")
        for attr in ASSET_ATTRS.get(tag,()):
            if d.get(attr):
                d[attr]=self.data_uri(d[attr],self.root)
        if d.get("style"):
            d["style"]=self.css(d["style"],self.root)
        for k,v in attrs:
            if k.startswith("on") and v:
                self.js(v)
        if d!=original:
            self.replace(raw,render(tag,d))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in self.stack:
            del self.stack[len(self.stack)-1-self.stack[::-1].index(tag):]

    def handle_data(self, data):
        parent=self.stack[-1] if self.stack else None
        if parent=="style":
            self.replace(data,self.css(data,self.root))
        elif parent=="script":
            self.js(data)

    def compile(self):
        self.feed(self.text)
        self.close()
        out, p = [], 0
        for start,end,replacement in self.edits:
            if p>start:
                raise ValueError("Overlapping edits")
            out.extend([self.text[p:start],replacement])
            p=end
        out.append(self.text[p:])
        return "".join(out),self.warnings,sorted(self.assets)


def prepare(source, bundle=False):
    path=Path(source).resolve(strict=True)
    text=read_utf8(path)
    if not text.strip() or "\x00" in text:
        raise ValueError("Expected a non-empty UTF-8 HTML document")
    return Source(text, path.parent, bundle).compile()

