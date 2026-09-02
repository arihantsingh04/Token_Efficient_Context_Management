"""Per-language extraction rules on top of tree-sitter-language-pack.

One `LanguageSpec` per language says:
  defs     - which node types are function/class definitions and how to find
             their name (field names to try; falls back to the first
             identifier-like child)
  calls    - which node types are calls and which field holds the callee
  imports  - which node types are import statements; `extract_imports`
             turns each into raw module specs ("./x", "com.a.B", "util/h.h")
             that graph.ImportResolver maps to files in the repo

Adding a language = adding a spec here (verify node types with
`tree-sitter parse` or the probe in the README).
"""
import re
from dataclasses import dataclass, field

from tree_sitter_language_pack import get_parser

# Leaf node types that carry a name.
NAME_TYPES = {"identifier", "type_identifier", "simple_identifier", "field_identifier",
              "property_identifier", "name", "constant", "namespace_identifier",
              "package_identifier", "shorthand_property_identifier", "init"}
# Node types that carry a string literal (imports).
STRING_TYPES = {"string", "string_literal", "interpreted_string_literal", "raw_string_literal",
                "system_lib_string", "quoted_attribute_value", "encapsed_string", "string_value",
                "string_content", "string_fragment", "uri"}
COMMENT_TYPES = {"comment", "block_comment", "line_comment", "doc_comment", "documentation_comment"}
# Fields we descend through when reducing a compound node to its name.
NAME_FIELDS = ("name", "property", "field", "attribute", "method", "declarator", "suffix",
               "constructor", "type")


@dataclass
class Def:
    kind: str                          # "function" | "class"
    name_fields: tuple = ("name",)
    value_types: tuple = ()            # only match if child 'value' has one of these types
    require_body: bool = False         # skip forward declarations (C/C++)
    body_sibling: str = ""             # Dart: body is the next sibling node of this type


@dataclass
class LanguageSpec:
    name: str
    exts: tuple
    fence: str
    defs: dict = field(default_factory=dict)      # node_type -> Def
    calls: dict = field(default_factory=dict)     # node_type -> callee field (or None = first child)
    imports: tuple = ()                           # node types that are imports
    doc_style: str = "comment"                    # "python" | "comment"
    chunk_only: bool = False                      # no structure: index as line chunks


def _fn(*names, **kw):
    return {n: Def("function", **kw) for n in names}


def _cls(*names, **kw):
    return {n: Def("class", **kw) for n in names}


_JS_DEFS = {**_fn("function_declaration", "generator_function_declaration", "method_definition",
                  "method_signature"),
            **_fn("variable_declarator", "public_field_definition",
                  value_types=("arrow_function", "function_expression", "function",
                               "generator_function")),
            **_cls("class_declaration", "abstract_class_declaration", "interface_declaration",
                   "enum_declaration", "type_alias_declaration")}
_JS_CALLS = {"call_expression": "function", "new_expression": "constructor"}
_JS_IMPORTS = ("import_statement", "export_statement", "call_expression")

LANGUAGES = [
    LanguageSpec("python", (".py",), "python",
                 defs={**_fn("function_definition"), **_cls("class_definition")},
                 calls={"call": "function"},
                 imports=("import_statement", "import_from_statement"),
                 doc_style="python"),
    LanguageSpec("javascript", (".js", ".jsx", ".mjs", ".cjs"), "javascript",
                 defs=_JS_DEFS, calls=_JS_CALLS, imports=_JS_IMPORTS),
    LanguageSpec("typescript", (".ts",), "typescript",
                 defs=_JS_DEFS, calls=_JS_CALLS, imports=_JS_IMPORTS),
    LanguageSpec("tsx", (".tsx",), "tsx",
                 defs=_JS_DEFS, calls=_JS_CALLS, imports=_JS_IMPORTS),
    LanguageSpec("java", (".java",), "java",
                 defs={**_fn("method_declaration", "constructor_declaration"),
                       **_cls("class_declaration", "interface_declaration", "enum_declaration",
                              "record_declaration", "annotation_type_declaration")},
                 calls={"method_invocation": "name", "object_creation_expression": "type"},
                 imports=("import_declaration",)),
    LanguageSpec("c", (".c", ".h"), "c",
                 defs={**_fn("function_definition", name_fields=("declarator",)),
                       **_cls("struct_specifier", "union_specifier", "enum_specifier",
                              require_body=True)},
                 calls={"call_expression": "function"},
                 imports=("preproc_include",)),
    LanguageSpec("cpp", (".cpp", ".cc", ".cxx", ".hpp", ".hh", ".hxx"), "cpp",
                 defs={**_fn("function_definition", name_fields=("declarator",)),
                       **_cls("class_specifier", "struct_specifier", "union_specifier",
                              "enum_specifier", require_body=True),
                       **_cls("namespace_definition")},
                 calls={"call_expression": "function", "new_expression": "type"},
                 imports=("preproc_include",)),
    LanguageSpec("csharp", (".cs",), "csharp",
                 defs={**_fn("method_declaration", "constructor_declaration",
                             "local_function_statement"),
                       **_cls("class_declaration", "interface_declaration", "struct_declaration",
                              "enum_declaration", "record_declaration")},
                 calls={"invocation_expression": "function", "object_creation_expression": "type"},
                 imports=("using_directive",)),
    LanguageSpec("go", (".go",), "go",
                 defs={**_fn("function_declaration", "method_declaration"), **_cls("type_spec")},
                 calls={"call_expression": "function"},
                 imports=("import_spec",)),
    LanguageSpec("rust", (".rs",), "rust",
                 defs={**_fn("function_item", "function_signature_item"),
                       **_cls("struct_item", "enum_item", "trait_item", "union_item"),
                       **_cls("impl_item", name_fields=("type",)),
                       **_cls("mod_item", require_body=True)},
                 calls={"call_expression": "function"},
                 imports=("use_declaration", "mod_item")),
    LanguageSpec("ruby", (".rb",), "ruby",
                 defs={**_fn("method", "singleton_method"), **_cls("class", "module")},
                 calls={"call": "method"},
                 imports=("call",)),
    LanguageSpec("php", (".php",), "php",
                 defs={**_fn("function_definition", "method_declaration"),
                       **_cls("class_declaration", "interface_declaration", "trait_declaration",
                              "enum_declaration")},
                 calls={"function_call_expression": "function", "member_call_expression": "name",
                        "scoped_call_expression": "name", "object_creation_expression": None},
                 imports=("namespace_use_declaration", "require_expression",
                          "require_once_expression", "include_expression",
                          "include_once_expression")),
    LanguageSpec("kotlin", (".kt", ".kts"), "kotlin",
                 defs={**_fn("function_declaration"),
                       **_cls("class_declaration", "object_declaration")},
                 calls={"call_expression": None},
                 imports=("import_header",)),
    LanguageSpec("swift", (".swift",), "swift",
                 defs={**_fn("function_declaration", "init_declaration",
                             "protocol_function_declaration"),
                       **_cls("class_declaration", "protocol_declaration")},
                 calls={"call_expression": None},
                 imports=("import_declaration",)),
    LanguageSpec("dart", (".dart",), "dart",
                 defs={**_fn("function_signature", body_sibling="function_body"),
                       **_cls("class_definition", "mixin_declaration", "enum_declaration",
                              "extension_declaration")},
                 calls={"selector": None},          # handled specially (see calls_in_dart)
                 imports=("import_specification",)),
    LanguageSpec("html", (".html", ".htm"), "html", imports=("attribute",), chunk_only=True),
    LanguageSpec("css", (".css", ".scss"), "css", imports=("import_statement", "call_expression"),
                 chunk_only=True),
]

BY_NAME = {l.name: l for l in LANGUAGES}
# Languages whose symbols may call each other (call edges never cross families).
_FAMILY = {"javascript": "js", "typescript": "js", "tsx": "js", "c": "c", "cpp": "c"}


def family(lang):
    return _FAMILY.get(lang, lang)

BY_EXT = {e: l for l in LANGUAGES for e in l.exts}
SOURCE_EXTS = tuple(BY_EXT)
_parsers = {}


def spec_for(path):
    for ext, spec in BY_EXT.items():
        if path.endswith(ext):
            return spec
    return None


def parser_for(spec):
    if spec.name not in _parsers:
        _parsers[spec.name] = get_parser(spec.name)
    return _parsers[spec.name]


# ------------------------------------------------------------------ names
def leaf_name(node, text):
    """Reduce a name-carrying node (identifier, member expr, declarator...)
    to the bare name it ends in."""
    if node is None:
        return None
    if node.type in NAME_TYPES:
        return text(node)
    for f in NAME_FIELDS:
        c = node.child_by_field_name(f)
        if c is not None and c != node:
            n = leaf_name(c, text)
            if n:
                return n
    for c in reversed(node.named_children):
        if c.type in COMMENT_TYPES or c.type.endswith("arguments") or c.type.endswith("suffix") \
                and c.type != "navigation_suffix":
            continue
        n = leaf_name(c, text)
        if n:
            return n
    return None


def def_name(node, d, text):
    for f in d.name_fields:
        c = node.child_by_field_name(f)
        if c is not None:
            n = leaf_name(c, text)
            if n:
                return n
    for c in node.named_children:
        if c.type in NAME_TYPES:
            return text(c)
    return None


def qualified_prefix(spec, node, text):
    """Extra scope a definition carries in its own name: C++ `Foo::run` -> "Foo",
    Go receiver `func (s *S) M()` -> "S"."""
    if spec.name in ("c", "cpp"):
        n = node.child_by_field_name("declarator")
        while n is not None and n.type != "qualified_identifier" and n.type not in NAME_TYPES:
            n = n.child_by_field_name("declarator")
        if n is not None and n.type == "qualified_identifier":
            full = text(n).replace("::", ".").strip(".")
            return full.rsplit(".", 1)[0] if "." in full else ""
    if spec.name == "go" and node.type == "method_declaration":
        r = node.child_by_field_name("receiver")
        if r is not None:
            for t in _descendants(r, ("type_identifier",)):
                return text(t)
    return ""


def callee_name(node, field_name, text):
    callee = node.child_by_field_name(field_name) if field_name else \
        (node.named_children[0] if node.named_children else None)
    if callee is None:
        return None
    if callee.type.endswith("arguments") or callee.type == "call_suffix":
        return None
    return leaf_name(callee, text)


def calls_in_dart(node, text):
    """Dart: `a.b(c)` is `identifier selector(assignable) selector(argument_part)`."""
    if node.type != "selector" or not node.named_children \
            or node.named_children[0].type != "argument_part":
        return None
    prev = node.prev_named_sibling
    if prev is None:
        return None
    if prev.type == "selector":
        return leaf_name(prev, text)
    if prev.type in NAME_TYPES:
        return text(prev)
    return None


# ---------------------------------------------------------------- imports
_QUOTES = "\"'`<>; \t\n"


def _strip(s):
    return s.strip().strip(_QUOTES).strip()


def _first_string(node, text):
    stack = list(node.named_children)
    while stack:
        n = stack.pop(0)
        if n.type in STRING_TYPES:
            return _strip(text(n))
        stack.extend(n.named_children)
    return None


def extract_imports(spec, node, text):
    """Raw import specs for one node (already known to be of an import type)."""
    t = node.type
    lang = spec.name

    if lang == "python":
        if t == "import_statement":
            return [_strip(text(c.child_by_field_name("name") or c))
                    for c in node.named_children if c.type in ("dotted_name", "aliased_import")]
        mod = node.child_by_field_name("module_name")
        if mod is None:
            return []
        base = _strip(text(mod))  # ".x", "..a.b", "a.b"
        names = [_strip(text(c.child_by_field_name("name") or c))
                 for c in node.named_children if c.type in ("dotted_name", "aliased_import")
                 and c != mod]
        # `from a import b` where b may itself be a module
        return [base] + [(base.rstrip(".") + "." + n) if not base.endswith(".") else base + n
                         for n in names]

    if lang in ("javascript", "typescript", "tsx"):
        if t in ("import_statement", "export_statement"):
            src = node.child_by_field_name("source")
            return [_strip(text(src))] if src is not None else []
        fn = node.child_by_field_name("function")
        if fn is not None and text(fn) in ("require", "import"):
            args = node.child_by_field_name("arguments")
            if args is not None and args.named_children and args.named_children[0].type == "string":
                return [_strip(text(args.named_children[0]))]
        return []

    if lang == "java":
        s = _strip(text(node)).removeprefix("import").strip()
        s = s.removeprefix("static").strip()
        return [s.removesuffix(".*")]

    if lang in ("c", "cpp"):
        p = node.child_by_field_name("path")
        return [_strip(text(p))] if p is not None else []

    if lang == "csharp":
        return [_strip(text(c)) for c in node.named_children
                if c.type in ("identifier", "qualified_name")]

    if lang == "go":
        p = node.child_by_field_name("path")
        return [_strip(text(p))] if p is not None else []

    if lang == "rust":
        if t == "mod_item":
            if node.child_by_field_name("body") is not None:
                return []
            n = node.child_by_field_name("name")
            return [text(n)] if n is not None else []
        arg = node.child_by_field_name("argument")
        if arg is None:
            return []
        s = _strip(text(arg))
        m = re.match(r"^(.*?)\{(.*)\}$", s, re.S)
        if not m:
            return [s]
        prefix, inner = m.group(1), m.group(2)
        return [prefix + re.sub(r"\s+as\s+\w+$", "", x.strip()) for x in inner.split(",") if x.strip()]

    if lang == "ruby":
        m = node.child_by_field_name("method")
        if m is None or text(m) not in ("require", "require_relative", "load"):
            return []
        args = node.child_by_field_name("arguments")
        if args is None or not args.named_children:
            return []
        s = _first_string(args, text)
        return [("./" + s if text(m) == "require_relative" and not s.startswith(".") else s)] if s else []

    if lang == "php":
        if t == "namespace_use_declaration":
            return [_strip(text(c)).replace("\\", "/") for c in _descendants(node, ("qualified_name", "name"))
                    if c.parent is not None and c.parent.type in ("namespace_use_clause",
                                                                  "namespace_use_declaration")]
        s = _first_string(node, text)
        return [s] if s else []

    if lang in ("kotlin", "swift"):
        return [_strip(text(c)) for c in node.named_children if c.type == "identifier"]

    if lang == "dart":
        s = _first_string(node, text)
        return [s] if s else []

    if lang == "html":
        name = node.child_by_field_name("name") or (node.named_children[0] if node.named_children else None)
        if name is None or text(name) not in ("src", "href"):
            return []
        s = _first_string(node, text)
        return [s] if s and not s.startswith(("http:", "https:", "//", "data:", "#")) else []

    if lang == "css":
        if t == "call_expression":
            fn = node.named_children[0] if node.named_children else None
            if fn is None or text(fn) != "url":
                return []
            args = node.named_children[1] if len(node.named_children) > 1 else None
            if args is None:
                return []
            s = _first_string(args, text) or (_strip(text(args.named_children[0]))
                                             if args.named_children else None)
        else:
            s = _first_string(node, text)
        return [s] if s and s.endswith((".css", ".scss")) and not s.startswith(("http", "//")) else []

    return []


def _descendants(node, types):
    out, stack = [], [node]
    while stack:
        n = stack.pop()
        if n.type in types:
            out.append(n)
        stack.extend(n.named_children)
    return out


# ------------------------------------------------------------- docstrings
_COMMENT_MARK = re.compile(r"^\s*(/\*\*?|\*/|\*|//+!?|#+|///|--)\s?", re.M)


def doc_comment(node, text):
    """Comment block immediately above a definition (JSDoc, javadoc, ///, #)."""
    parts = []
    prev = node.prev_named_sibling
    while prev is not None and prev.type in COMMENT_TYPES and len(parts) < 6 \
            and node.start_point[0] - prev.end_point[0] <= 1:
        parts.append(text(prev))
        node, prev = prev, prev.prev_named_sibling
    if not parts and node.parent is not None and node.parent.type in ("export_statement",
                                                                       "decorated_definition",
                                                                       "template_declaration"):
        return doc_comment(node.parent, text)
    if not parts:
        return ""
    raw = "\n".join(reversed(parts))
    raw = _COMMENT_MARK.sub("", raw).replace("*/", "")
    return " ".join(raw.split())[:400]
