"""Prototype A2: one HashMap<FileActionKey, FileState>, partitioned into the public sets at the end."""
import sys
r = sys.argv[1]
p = r + "/kernel/src/incremental_scan/mod.rs"
s = open(p).read()
def sub(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a)
    s = s.replace(a, b)
sub("use std::collections::HashSet;", "use std::collections::hash_map::Entry;\nuse std::collections::{HashMap, HashSet};")
sub("            seen_file_keys: HashSet::new(),\n            live_adds: HashSet::new(),\n            removes: HashSet::new(),\n",
    "            files: HashMap::new(),\n            unused: HashSet::new(),\n")
sub("    seen_file_keys: HashSet<FileActionKey>,\n    live_adds: HashSet<FileActionKey>,\n    removes: HashSet<FileActionKey>,\n    errored",
    "    files: HashMap<FileActionKey, FileState>,\n    unused: HashSet<FileActionKey>,\n    errored")
sub("                    &mut self.seen_file_keys,\n                    &mut self.live_adds,\n                    &mut self.removes,\n",
    "                    &mut self.unused,\n                    &mut self.files,\n")
sub("        Ok(IncrementalScanSummary {\n            base_version: self.base_version,\n            target_version: self.target_version,\n            live_adds: self.live_adds,\n            removes: self.removes,\n",
'''        let count = |s| self.files.values().filter(|v| **v == s).count();
        let mut live_adds = HashSet::with_capacity(count(FileState::LiveAdd));
        let mut removes = HashSet::with_capacity(count(FileState::Removed));
        for (key, state) in self.files {
            match state {
                FileState::LiveAdd => _ = live_adds.insert(key),
                FileState::Removed => _ = removes.insert(key),
                FileState::PrunedAdd => {}
            }
        }
        Ok(IncrementalScanSummary {
            base_version: self.base_version,
            target_version: self.target_version,
            live_adds,
            removes,
''')
sub('            .field("live_adds", &self.live_adds.len())\n            .field("removes", &self.removes.len())\n', '            .field("files", &self.files.len())\n')
sub("    seen_file_keys: &mut HashSet<FileActionKey>,\n    live_adds: &mut HashSet<FileActionKey>,\n    removes: &mut HashSet<FileActionKey>,\n",
    "    seen_file_keys: &mut HashSet<FileActionKey>,\n    files: &mut HashMap<FileActionKey, FileState>,\n")
sub("        live_adds,\n        removes,\n    };\n    visitor", "        files,\n    };\n    visitor")
sub("    live_adds: &'a mut HashSet<FileActionKey>,\n    removes: &'a mut HashSet<FileActionKey>,\n}",
    "    files: &'a mut HashMap<FileActionKey, FileState>,\n}\n\n#[derive(Clone, Copy, PartialEq, Eq)]\nenum FileState {\n    LiveAdd,\n    Removed,\n    PrunedAdd,\n}")
old = s[s.index("            // Both Adds AND Removes update the seen set."):s.index("        Ok(())\n    }\n}\n\n#[cfg(all(test")]
sub(old, '''            if let Entry::Vacant(entry) = self.files.entry(key) {
                entry.insert(match (is_add, self.keep_add[i]) {
                    (false, _) => FileState::Removed,
                    (true, false) => FileState::PrunedAdd,
                    (true, true) => {
                        self.adds_sel[i] = true;
                        FileState::LiveAdd
                    }
                });
            }
        }

''')
open(p, "w").write(s)
