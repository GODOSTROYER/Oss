"""Prototype for #3233: Box<str> fields in FileActionKey."""
import sys
p = sys.argv[1] + "/kernel/src/log_replay/mod.rs"
s = open(p).read()
def sub(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)
sub("    path: String,\n    dv_unique_id: Option<String>,\n}", "    path: Box<str>,\n    dv_unique_id: Option<Box<str>>,\n}")
sub("        let path = path.into();\n        Self { path, dv_unique_id }", "        Self {\n            path: path.into().into_boxed_str(),\n            dv_unique_id: dv_unique_id.map(String::into_boxed_str),\n        }")
open(p, "w").write(s)
