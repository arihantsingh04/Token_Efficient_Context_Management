import os
import posixpath
import re
import networkx as nx
from networkx.readwrite import json_graph

from languages import SOURCE_EXTS, family

# Files that stand for their directory when imported ("import pkg" -> pkg/__init__.py)
_DIR_FILES = ("__init__", "index", "mod", "main", "lib")
_EXT_RE = re.compile("(" + "|".join(re.escape(e) for e in sorted(SOURCE_EXTS, key=len, reverse=True)) + ")$")


class ImportResolver:
    """Map raw import specs from any language to files inside the repo.

    Handles dotted modules (Python `a.b.c`, Java `com.a.B`, Kotlin, C#),
    relative paths (JS `./x`, C `"util/h.h"`, Ruby `require_relative`, Dart,
    HTML/CSS hrefs, Python `..mod`), `::` paths (Rust, PHP `\\`) and, as a
    last resort, a unique basename match. Unresolved specs (stdlib, third
    party) are dropped.
    """

    def __init__(self, files, repo_path):
        self.repo = os.path.abspath(repo_path)
        self.by_rel = {}      # "src/a/b.py"  -> abs
        self.by_noext = {}    # "src/a/b"     -> abs   (+ "src/a" for index/__init__ files)
        self.by_base = {}     # "b"           -> [abs, ...]
        self.by_dir = {}      # "src/a"       -> [abs, ...]   (package = directory)
        for f in files:
            rel = os.path.relpath(f, self.repo).replace(os.sep, "/")
            self.by_rel[rel] = f
            noext = _EXT_RE.sub("", rel)
            self.by_noext.setdefault(noext, f)
            base = posixpath.basename(noext)
            self.by_base.setdefault(base, []).append(f)
            self.by_dir.setdefault(posixpath.dirname(noext), []).append(f)
            if base in _DIR_FILES:
                d = posixpath.dirname(noext)
                if d:
                    self.by_noext.setdefault(d, f)
        # Segment-aligned suffix indexes: "c", "b/c", "a/b/c" -> entries whose path ends
        # that way, in insertion order. Suffix lookups used to scan every file for every
        # import (186M str.endswith calls to index django); now each is a dict hit.
        self._suf_noext = self._suffix_index(self.by_noext.items())
        self._suf_rel = self._suffix_index(self.by_rel.items())
        self._suf_dir = self._suffix_index((d, d) for d in self.by_dir)

    @staticmethod
    def _suffix_index(items):
        idx = {}
        for k, f in items:
            parts = k.split("/")
            for i in range(len(parts)):
                idx.setdefault("/".join(parts[i:]), []).append((k, f))
        return idx

    def _lookup(self, key):
        key = posixpath.normpath(key).lstrip("./")
        if key in ("", "."):
            return None
        return self.by_rel.get(key) or self.by_noext.get(key)

    def _package(self, key):
        """A directory imported as a package (Go): its representative file."""
        hits = [d for d, _ in self._suf_dir.get(key, ())]
        if len(hits) != 1:
            return None
        files = sorted(self.by_dir[hits[0]])
        base = posixpath.basename(hits[0])
        for f in files:
            if _EXT_RE.sub("", posixpath.basename(f.replace(os.sep, "/"))) in (base,) + _DIR_FILES:
                return f
        return files[0]

    def _suffix(self, key, importer_rel):
        """Unique (or nearest to the importer) file whose path ends with /key."""
        hits = self._suf_noext.get(key, [])
        if not hits:
            hits = self._suf_rel.get(key, [])
        if not hits:
            return self._package(key) if "/" in key else None
        if len(hits) == 1:
            return hits[0][1]
        imp_dir = posixpath.dirname(importer_rel)
        return max(hits, key=lambda kf: len(posixpath.commonprefix([posixpath.dirname(kf[0]), imp_dir])))[1]

    def resolve(self, importer, spec):
        if not spec:
            return None
        importer_rel = os.path.relpath(importer, self.repo).replace(os.sep, "/")
        imp_dir = posixpath.dirname(importer_rel)
        s = spec.strip().strip("\"'<>;").strip()
        if not s or s.startswith(("http:", "https:", "//", "data:", "#")):
            return None
        s = s.replace("\\", "/")
        has_ext = bool(_EXT_RE.search(s))

        # Python relative: ".x", "..a.b", "." -> path relative to importer dir
        if re.match(r"^\.+[A-Za-z_]", s) or re.fullmatch(r"\.+", s):
            dots = len(s) - len(s.lstrip("."))
            rest = s[dots:].replace(".", "/")
            base = imp_dir
            for _ in range(dots - 1):
                base = posixpath.dirname(base)
            return self._lookup(posixpath.join(base, rest) if rest else base)

        # Explicit relative path (JS, Ruby require_relative, Dart, HTML)
        if s.startswith(("./", "../")):
            return self._lookup(posixpath.join(imp_dir, s))

        # Path-like (has '/' or an extension): try importer dir, then root, then suffix
        if "/" in s or has_ext:
            key = s[1:] if s.startswith("/") else s
            for cand in (posixpath.join(imp_dir, key), key):
                hit = self._lookup(cand)
                if hit:
                    return hit
            key = re.sub(r"^package:", "", key)
            hit = self._suffix(key, importer_rel)
            if hit:
                return hit
            # Dart "package:app/x.dart" -> lib/x.dart, Go "example.com/app/helper"
            # -> helper/: drop leading segments until something matches
            parts = key.split("/")
            for i in range(1, len(parts)):
                sub = "/".join(parts[i:])
                hit = self._suffix(sub, importer_rel) if "/" in sub else self._package(sub)
                if hit:
                    return hit
            return self._basename(key, importer_rel)

        # Dotted / scoped module path: a.b.c, com.a.B, crate::util::x, App\Util\Helper
        key = re.sub(r"^(crate|self|super)::", "", s).replace("::", "/").replace(".", "/")
        key = key.strip("/")
        if not key:
            return None
        hit = self._lookup(key) or self._lookup(posixpath.join(imp_dir, key))
        if hit:
            return hit
        hit = self._suffix(key, importer_rel)
        if hit:
            return hit
        # "from a.b import c" where c is a symbol, not a module: resolve a.b
        if "/" in key:
            hit = self._suffix(posixpath.dirname(key), importer_rel)
            if hit:
                return hit
        return self._basename(key, importer_rel)

    def _basename(self, key, importer_rel):
        base = _EXT_RE.sub("", posixpath.basename(key))
        hits = self.by_base.get(base, [])
        if len(hits) == 1 and base not in _DIR_FILES:
            return hits[0]
        return None


class DependencyGraph:
    def __init__(self):
        self.graph = nx.DiGraph()

    def reset(self):
        self.graph = nx.DiGraph()

    def add_node(self, node_id, **kwargs):
        """Add a node (e.g., file or function) to the graph."""
        self.graph.add_node(node_id, **kwargs)

    def add_edge(self, source, target, relationship_type="imports"):
        """Add a dependency edge between nodes."""
        self.graph.add_edge(source, target, type=relationship_type)

    # -- queries -----------------------------------------------------------
    def get_dependencies(self, node_id, depth=1):
        """Retrieve dependencies for a given node up to a certain depth (BFS).

        Follows both outgoing (what this node uses) and incoming (what uses
        this node) edges — both directions are useful context.
        """
        if not self.graph.has_node(node_id):
            return []
        dependencies = set()
        queue = [(node_id, 0)]
        while queue:
            current_node, current_depth = queue.pop(0)
            if current_depth >= depth:
                continue
            for neighbor in list(self.graph.successors(current_node)) + \
                            list(self.graph.predecessors(current_node)):
                if neighbor != node_id and neighbor not in dependencies:
                    dependencies.add(neighbor)
                    queue.append((neighbor, current_depth + 1))
        return list(dependencies)

    def _edges(self, node_id, direction, rel_type):
        if not self.graph.has_node(node_id):
            return []
        if direction == "out":
            return [t for _, t, d in self.graph.out_edges(node_id, data=True) if d.get("type") == rel_type]
        return [s for s, _, d in self.graph.in_edges(node_id, data=True) if d.get("type") == rel_type]

    def callees(self, node_id):
        """Functions this symbol calls."""
        return self._edges(node_id, "out", "calls")

    def callers(self, node_id):
        """Functions that call this symbol — the ones that break if its
        signature or behaviour changes."""
        return self._edges(node_id, "in", "calls")

    def imports(self, file_id):
        return self._edges(file_id, "out", "imports")

    def imported_by(self, file_id):
        return self._edges(file_id, "in", "imports")

    def contains(self, file_id):
        return self._edges(file_id, "out", "contains")

    def file_of(self, node_id):
        return self.graph.nodes[node_id].get("file", node_id) if self.graph.has_node(node_id) else None

    def get_node_data(self, node_id):
        if self.graph.has_node(node_id):
            return self.graph.nodes[node_id]
        return {}

    def find_symbols(self, name):
        """All nodes whose name or qualname equals / ends with `name`."""
        name = name.strip()
        hits = []
        for n, d in self.graph.nodes(data=True):
            if d.get("type") == "file":
                continue
            q = d.get("qualname", d.get("name", ""))
            if q == name or d.get("name") == name or q.endswith("." + name):
                hits.append(n)
        return hits

    # -- construction ------------------------------------------------------
    def build_from_parsed_data(self, parsed_data, imports_data, repo_path):
        """Build the graph from RepositoryParser output.

        parsed_data:  {file_path: [ {name, qualname, type, content, calls, ...} ]}
        imports_data: {file_path: [raw import specs]}

        Edges created:
          file --contains--> function/class      (structure)
          file --imports--> file                 (import resolution, any language)
          function --calls--> function           (name-based call graph)
        """
        resolver = ImportResolver(list(parsed_data), repo_path)

        # Index function/class names so calls can be resolved to nodes
        symbol_index = {}

        # Pass 1: nodes and containment edges
        for file_path, items in parsed_data.items():
            lang = items[0].get("lang", "") if items else ""
            self.add_node(file_path, type="file", rel=os.path.relpath(file_path, repo_path), lang=lang)
            for item in items:
                node_id = f"{file_path}::{item['qualname']}"
                self.add_node(node_id, type=item["type"],
                              name=item["name"],
                              qualname=item["qualname"],
                              signature=item["signature"],
                              docstring=item.get("docstring", ""),
                              start_line=item["start_line"],
                              end_line=item["end_line"],
                              file=file_path,
                              lang=item.get("lang", ""))
                self.add_edge(file_path, node_id, relationship_type="contains")
                if item["type"] != "chunk":
                    symbol_index.setdefault(item["name"], []).append(node_id)

        # Pass 2: import edges (file -> file), resolved within the repo
        for file_path, specs in imports_data.items():
            for spec in specs:
                target = resolver.resolve(file_path, spec)
                if target and target != file_path:
                    self.add_edge(file_path, target, relationship_type="imports")

        # Pass 3: call edges (function -> function), matched by name.
        # Prefer targets in the same file or an imported file to reduce
        # false positives from common names (get, run, __init__ ...).
        for file_path, items in parsed_data.items():
            imported_files = set(self.imports(file_path))
            fam = family(items[0].get("lang", "")) if items else ""
            for item in items:
                source_id = f"{file_path}::{item['qualname']}"
                for called_name in item.get("calls", []):
                    targets = [t for t in symbol_index.get(called_name, [])
                               if t != source_id and family(self.graph.nodes[t].get("lang", "")) == fam]
                    if not targets:
                        continue
                    local = [t for t in targets if t.startswith(file_path + "::")
                             or t.split("::")[0] in imported_files]
                    for target_id in (local or targets):
                        self.add_edge(source_id, target_id, relationship_type="calls")

    def stats(self):
        return {
            "nodes": self.graph.number_of_nodes(),
            "edges": self.graph.number_of_edges()
        }

    # -- persistence -------------------------------------------------------
    def to_dict(self):
        return json_graph.node_link_data(self.graph, edges="links")

    def load_dict(self, data):
        self.graph = json_graph.node_link_graph(data, directed=True, edges="links")
