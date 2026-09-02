"""Multi-language source parser (tree-sitter via tree-sitter-language-pack).

For every supported file (see languages.SOURCE_EXTS) returns the functions /
classes with qualified names, signatures, doc comments, calls and line ranges,
plus the raw import specs. Files with no recognisable structure (HTML, CSS,
plain scripts) are split into line chunks so they are still searchable.
"""
import os

from languages import (spec_for, parser_for, def_name, callee_name, calls_in_dart,
                       extract_imports, doc_comment, qualified_prefix, SOURCE_EXTS)

SKIP_DIRS = ('venv', 'env', '.venv', '__pycache__', 'node_modules', 'build', 'dist',
             'site-packages', 'target', 'vendor', 'bin', 'obj', 'Pods', 'out', 'coverage')
MAX_FILE_BYTES = 1_500_000
CHUNK_LINES = 60


class RepositoryParser:
    def read_file(self, file_path):
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()

    def parse_file(self, file_path):
        spec = spec_for(file_path)
        if spec is None:
            raise ValueError(f"Unsupported file type: {file_path}")
        source_bytes = self.read_file(file_path).encode("utf8")
        tree = parser_for(spec).parse(source_bytes)
        return spec, source_bytes, tree.root_node

    @staticmethod
    def _text_fn(source_bytes):
        return lambda node: source_bytes[node.start_byte:node.end_byte].decode("utf8", "replace")

    def _text(self, source_bytes, node):
        return source_bytes[node.start_byte:node.end_byte].decode("utf8", "replace")

    # ------------------------------------------------------------ helpers
    def _python_docstring(self, node, text):
        body = node.child_by_field_name("body")
        if body is None or body.child_count == 0:
            return ""
        first = body.children[0]
        if first.type == "expression_statement" and first.child_count and first.children[0].type == "string":
            return text(first.children[0]).strip("\"' \n")[:400]
        return ""

    def _signature(self, node, content, text, end_node=None):
        body = node.child_by_field_name("body")
        if body is not None and body.start_byte > node.start_byte:
            sig = text(node)[:body.start_byte - node.start_byte]
        elif end_node is not None:
            sig = text(node)
        else:
            sig = content.split("\n")[0]
        lines = [l for l in sig.split("\n")
                 if l.strip() and not l.strip().startswith(("#", "//", "/*", "*", "--"))]
        return " ".join(" ".join(lines).split()).rstrip(" {:")[:200]

    def _chunks(self, file_path, spec, source_bytes):
        lines = source_bytes.decode("utf8", "replace").split("\n")
        items = []
        for i in range(0, len(lines), CHUNK_LINES):
            block = lines[i:i + CHUNK_LINES]
            if not "".join(block).strip():
                continue
            start, end = i + 1, i + len(block)
            label = f"[L{start}-{end}]"
            items.append({"type": "chunk", "name": label, "qualname": label, "parent": None,
                          "content": "\n".join(block), "signature": block[0].strip()[:200],
                          "docstring": "", "calls": [], "start_line": start, "end_line": end,
                          "lang": spec.name})
        return items

    # ------------------------------------------------------------ public
    def extract_functions_and_classes(self, file_path):
        """Return every function/class in the file.

        Each item has: type ("function_definition" | "class_definition" | "chunk"),
        name, qualname (Class.method), content, signature, docstring, calls,
        start_line, end_line, parent, lang.
        """
        spec, source_bytes, root = self.parse_file(file_path)
        text = self._text_fn(source_bytes)
        extracted, seen = [], {}
        if spec.chunk_only:
            return self._chunks(file_path, spec, source_bytes)

        def traverse(node, scope):
            d = spec.defs.get(node.type)
            if d is not None:
                if d.value_types:
                    v = node.child_by_field_name("value")
                    if v is None or v.type not in d.value_types:
                        d = None
                if d is not None and d.require_body and node.child_by_field_name("body") is None:
                    d = None
            if d is not None:
                name = def_name(node, d, text)
                if name:
                    # Dart: `function_signature` + sibling `function_body`
                    end_node = None
                    if d.body_sibling:
                        anchor = node.parent if node.parent is not None and \
                            node.parent.type == "method_signature" else node
                        nxt = anchor.next_named_sibling
                        if nxt is not None and nxt.type == d.body_sibling:
                            end_node = nxt
                    end_byte = end_node.end_byte if end_node else node.end_byte
                    content = source_bytes[node.start_byte:end_byte].decode("utf8", "replace")
                    prefix = qualified_prefix(spec, node, text)
                    local = (prefix + "." + name) if prefix else name
                    qualname = ".".join(scope + [local])
                    # Overloads / `impl` blocks: keep node ids unique per file
                    seen[qualname] = seen.get(qualname, 0) + 1
                    if seen[qualname] > 1:
                        qualname += f"#{seen[qualname]}"
                    doc = self._python_docstring(node, text) if spec.doc_style == "python" \
                        else doc_comment(node, text)
                    extracted.append({
                        "type": d.kind + "_definition",
                        "name": name,
                        "qualname": qualname,
                        "parent": scope[-1] if scope else None,
                        "content": content,
                        "signature": self._signature(node, content, text, end_node),
                        "docstring": doc,
                        "calls": self._calls(spec, node, text, end_node),
                        "start_line": node.start_point[0] + 1,
                        "end_line": (end_node or node).end_point[0] + 1,
                        "lang": spec.name,
                    })
                    scope = scope + [local]
            for child in node.children:
                traverse(child, scope)

        traverse(root, [])
        if not extracted:
            return self._chunks(file_path, spec, source_bytes)
        return extracted

    def _calls(self, spec, node, text, end_node=None):
        """Names of functions called inside a definition."""
        calls = set()

        def walk(n):
            if spec.name == "dart":
                name = calls_in_dart(n, text)
            elif n.type in spec.calls:
                name = callee_name(n, spec.calls[n.type], text)
            else:
                name = None
            if name and name not in ("this", "self", "super"):
                calls.add(name)
            for child in n.children:
                walk(child)

        walk(node)
        if end_node is not None:
            walk(end_node)
        return sorted(calls)

    def extract_imports(self, file_path):
        """Raw import specs of a file (resolved to files by graph.ImportResolver)."""
        spec, source_bytes, root = self.parse_file(file_path)
        text = self._text_fn(source_bytes)
        out = []

        def traverse(node):
            if node.type in spec.imports:
                for s in extract_imports(spec, node, text):
                    if s and s not in out:
                        out.append(s)
            for child in node.children:
                traverse(child)

        traverse(root)
        return out

    def get_all_source_files(self, repo_path):
        files = []
        repo_path = os.path.abspath(repo_path)
        for root, dirs, names in os.walk(repo_path):
            # Prune hidden dirs / virtualenvs / build output so os.walk never descends.
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in SKIP_DIRS]
            for name in names:
                if not name.endswith(SOURCE_EXTS) or ".min." in name:
                    continue
                path = os.path.join(root, name)
                try:
                    if os.path.getsize(path) > MAX_FILE_BYTES:
                        continue
                except OSError:
                    continue
                files.append(path)
        return files

    # Backwards compatibility
    get_all_python_files = get_all_source_files
