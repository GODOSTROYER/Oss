"""Prototype A1: stop cloning keys; the seen set is the disjoint union of three sets."""
import sys
r = sys.argv[1]
p = r + "/kernel/src/incremental_scan/mod.rs"
s = open(p).read()
old = s[s.index("            // Both Adds AND Removes update the seen set."):s.index("        Ok(())\n    }\n}\n\n#[cfg(all(test")]
new = '''            // Both Adds AND Removes count as seen. A duplicate Add for a file removed earlier in
            // the range (later chronologically, since we read newest first) must not leak through.
            // The three sets are disjoint and together hold every key seen so far, so each key is
            // stored exactly once.
            if self.live_adds.contains(&key)
                || self.removes.contains(&key)
                || self.deduplicator.is_seen(&key)
            {
                continue;
            }

            if !is_add {
                self.removes.insert(key);
            } else if self.keep_add[i] {
                self.adds_sel[i] = true;
                self.live_adds.insert(key);
            } else {
                // Remember the pruned Add so an older duplicate stays suppressed (newest-wins).
                self.deduplicator.check_and_record_seen(key);
            }
        }

'''
assert s.count(old) == 1
open(p, "w").write(s.replace(old, new).replace("seen_file_keys", "pruned_adds"))
p = r + "/kernel/src/log_replay/mod.rs"
s = open(p).read()
m = "    /// Extracts a file action key and determines if it's an add operation.\n"
assert s.count(m) == 1
s = s.replace(m, '''    /// Returns whether `key` was already recorded, without recording it.
    pub(crate) fn is_seen(&self, key: &FileActionKey) -> bool {
        self.seen_file_keys.contains(key)
    }

''' + m)
open(p, "w").write(s)
