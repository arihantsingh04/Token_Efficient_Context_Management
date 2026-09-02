"""Multi-language parser + import/call resolution check.

Builds a tiny repo with one "helper" and one "main" file per language, parses
it, builds the graph and asserts that for every language:
  - the main file's function/class definitions are found,
  - main --imports--> helper is resolved (where the language has file imports),
  - main's code --calls--> helper's function is linked.

Run:  venv\\Scripts\\python.exe test_languages.py
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parser import RepositoryParser   # noqa: E402
from graph import DependencyGraph     # noqa: E402
from languages import family          # noqa: E402

# (path, content) per language. Each main file calls `go` from its helper.
FIXTURE = {
    "python": [("py/pkg/__init__.py", ""),
               ("py/pkg/helper.py", 'def go(x):\n    """Helper."""\n    return x\n'),
               ("py/pkg/main.py", "from .helper import go\n\nclass Foo:\n    def run(self):\n        return go(1)\n")],
    "javascript": [("js/src/utils/helper.js", "/** Helper. */\nexport function go(x) { return x; }\n"),
                   ("js/src/index.js", 'import go from "./utils/helper";\nexport const run = (a) => go(a);\nclass K { m() { return run(1); } }\n')],
    "typescript": [("ts/helper.ts", "export function go(x: number): number { return x; }\n"),
                   ("ts/main.tsx", 'import { go } from "./helper";\nexport default class C { go2(): number { return go(1); } }\n')],
    "java": [("java/com/ex/util/Helper.java", "package com.ex.util;\npublic class Helper { public static int go(int x) { return x; } }\n"),
             ("java/com/ex/Main.java", "package com.ex;\nimport com.ex.util.Helper;\npublic class Main { public static void main(String[] a){ Helper.go(1); } }\n")],
    "c": [("c/util/helper.h", "int go(int x);\n"),
          ("c/util/helper.c", '#include "helper.h"\nint go(int x) { return x; }\n'),
          ("c/main.c", '#include <stdio.h>\n#include "util/helper.h"\nint main(void) { return go(1); }\n')],
    "cpp": [("cpp/helper.hpp", "namespace ns { class Helper { public: static int go(int x); }; }\n"),
            ("cpp/main.cpp", '#include "helper.hpp"\nnamespace ns { int Helper::go(int x) { return x; } }\nint main() { return ns::Helper::go(1); }\n')],
    "csharp": [("cs/Helper.cs", "namespace Ex.Util { public class Helper { public static int Go(int x) => x; } }\n"),
               ("cs/Program.cs", "using Ex.Util;\nnamespace Ex { public class Program { public static void Main() { Helper.Go(1); } } }\n")],
    "go": [("go/helper/helper.go", "package helper\nfunc Go(x int) int { return x }\n"),
           ("go/main.go", 'package main\nimport "example.com/app/helper"\ntype S struct{ x int }\nfunc (s *S) M() int { return helper.Go(s.x) }\nfunc main() { s := &S{}; s.M() }\n')],
    "rust": [("rs/src/util/mod.rs", "pub mod helper;\n"),
             ("rs/src/util/helper.rs", "pub fn go(x: i32) -> i32 { x }\n"),
             ("rs/src/main.rs", "mod util;\nuse crate::util::helper;\npub struct S { x: i32 }\nimpl S { pub fn new() -> Self { S { x: helper::go(1) } } }\nfn main() { let s = S::new(); }\n")],
    "ruby": [("rb/util/helper.rb", "module Util\n  def self.go(x); x; end\nend\n"),
             ("rb/main.rb", 'require_relative "util/helper"\nclass Main\n  def run; Util.go(1); end\nend\n')],
    "php": [("php/Util/Helper.php", "<?php\nnamespace App\\Util;\nclass Helper { public static function go($x) { return $x; } }\n"),
            ("php/index.php", "<?php\nnamespace App;\nuse App\\Util\\Helper;\nfunction top($a) { return Helper::go($a); }\n")],
    "kotlin": [("kt/com/ex/Helper.kt", "package com.ex\nobject Helper { fun go(x: Int) = x }\n"),
               ("kt/com/ex/Main.kt", "package com.ex\nimport com.ex.Helper\nclass Main {\n  fun run(): Int {\n    return Helper.go(1)\n  }\n}\n")],
    "swift": [("swift/Helper.swift", "struct Helper { static func go(_ x: Int) -> Int { return x } }\n"),
              ("swift/Main.swift", "class Main {\n  func run() -> Int {\n    return Helper.go(1)\n  }\n}\n")],
    "dart": [("dart/lib/util/helper.dart", "int go(int x) => x;\n"),
             ("dart/lib/main.dart", "import 'package:app/util/helper.dart';\nclass Main {\n  int run() { return go(1); }\n}\n")],
    "html": [("web/js/app.js", "function boot() { }\n"),
             ("web/index.html", '<html><head><script src="js/app.js"></script></head><body></body></html>\n')],
    "css": [("web/css/base.css", "* { margin: 0 }\n"),
            ("web/css/site.css", '@import "base.css";\nbody { color: red; }\n')],
}
# language -> (main file, helper file, a symbol expected in main, helper symbol called)
EXPECT = {
    "python": ("py/pkg/main.py", "py/pkg/helper.py", "Foo.run", "go"),
    "javascript": ("js/src/index.js", "js/src/utils/helper.js", "run", "go"),
    "typescript": ("ts/main.tsx", "ts/helper.ts", "C.go2", "go"),
    "java": ("java/com/ex/Main.java", "java/com/ex/util/Helper.java", "Main.main", "Helper.go"),
    "c": ("c/main.c", "c/util/helper.h", "main", None),
    "cpp": ("cpp/main.cpp", "cpp/helper.hpp", "main", None),
    "csharp": ("cs/Program.cs", None, "Program.Main", "Helper.Go"),      # `using` = namespace, not a file
    "go": ("go/main.go", "go/helper/helper.go", "S.M", "Go"),
    "rust": ("rs/src/main.rs", "rs/src/util/helper.rs", "S.new", "go"),
    "ruby": ("rb/main.rb", "rb/util/helper.rb", "Main.run", "Util.go"),
    "php": ("php/index.php", "php/Util/Helper.php", "top", "Helper.go"),
    "kotlin": ("kt/com/ex/Main.kt", "kt/com/ex/Helper.kt", "Main.run", "go"),
    "swift": ("swift/Main.swift", None, "Main.run", "Helper.go"),         # module-level imports
    "dart": ("dart/lib/main.dart", "dart/lib/util/helper.dart", "Main.run", "go"),
    "html": ("web/index.html", "web/js/app.js", None, None),
    "css": ("web/css/site.css", "web/css/base.css", None, None),
}


def build_fixture(root):
    for files in FIXTURE.values():
        for rel, content in files:
            p = os.path.join(root, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(content)


def main():
    root = tempfile.mkdtemp(prefix="polyrepo_")
    try:
        build_fixture(root)
        parser, graph = RepositoryParser(), DependencyGraph()
        parsed, imports = {}, {}
        for f in parser.get_all_source_files(root):
            parsed[f] = parser.extract_functions_and_classes(f)
            imports[f] = parser.extract_imports(f)
        graph.build_from_parsed_data(parsed, imports, root)

        def abs_(rel):
            return os.path.join(root, rel.replace("/", os.sep))

        failures = []
        for lang, (main, helper, sym, callee) in EXPECT.items():
            m = abs_(main)
            names = {it["qualname"] for it in parsed.get(m, [])}
            if sym and sym not in names:
                failures.append(f"{lang}: symbol {sym} not found in {main} (got {sorted(names)})")
            if helper and abs_(helper) not in graph.imports(m):
                failures.append(f"{lang}: import edge {main} -> {helper} missing")
            if callee:
                src = f"{m}::{sym}"
                callees = {graph.get_node_data(c).get("qualname") for c in graph.callees(src)}
                if callee not in callees:
                    failures.append(f"{lang}: call edge {sym} -> {callee} missing (got {sorted(callees)})")
            # No call edges may cross language families
            for it in parsed.get(m, []):
                for c in graph.callees(f"{m}::{it['qualname']}"):
                    if family(graph.get_node_data(c).get("lang")) != family(lang):
                        failures.append(f"{lang}: cross-language call edge to {c}")
        print(f"{len(parsed)} files, graph {graph.stats()}, {len(EXPECT)} languages")
        if failures:
            print("FAILURES:")
            for x in failures:
                print("  -", x)
            sys.exit(1)
        print("OK: definitions, import edges and call edges verified for all languages")
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
