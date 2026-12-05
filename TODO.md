# Calltree — TODO / Improvements

Improvements identified during the frictionless-navigation code analysis.

## Applied

- [x] **Fix current-function label navigation for mangled names.** The label
  showed the demangled name but `goto_func` looked it up via
  `get_functions_by_name` (raw name) → `IndexError` crash. Now caches the
  actual `Function` object and navigates directly, with a guarded name-lookup
  fallback and a `binary_view is None` guard.
  ([calltree.py](calltree.py) `CurrentFunctionNameLayout.goto_func`)
- [x] **Guard single-click navigation against `CoreSymbol` callers.**
  Imports/thunks have no `.call_sites`, causing `AttributeError`. Added an
  early return when the caller is a `CoreSymbol`.
  ([calltree.py](calltree.py) `CallTreeLayout.goto_first_func_use`)
- [x] **Keep cached current function in sync** for the current tab, the cleared
  (no-function) state, and pinned tabs.
  ([init.py](init.py) `notifyViewLocationChanged`, `pin_current_tab`)

## Pending — Navigation hardening

- [ ] **Address-accurate navigation (original `TODO`).** Navigating by
  `func.start` is coarse. `goto_first_func_use` only breaks on the *first*
  matching call site; cycle through multiple call sites on repeated clicks so
  users can step through every reference.
- [x] **Guard `goto_first_func_use` against `binary_view is None`**, mirroring
  the fix already applied in `goto_func`.
- [x] **Guard double-click `goto_func`.** `self.model.itemFromIndex(...).func`
  has no `None` check; a proxy index mapping to nothing will crash.
  ([calltree.py](calltree.py) `CallTreeLayout.goto_func`)
- [x] **Deterministic ordering of callers/callees.** `list(set(cur_func.callers))`
  dedupes by object but yields nondeterministic order, so the tree reorders
  between refreshes and makes navigation unpredictable. Sort by `start`/name.

## Pending — Robustness / correctness

- [ ] **Deep-copy pinned trees instead of rebuilding.** `pin_current_tab`
  re-runs `update_widget`, re-walking the call graph (existing `TODO`). Snapshot
  the built model instead.
  ([init.py](init.py) `pin_current_tab`)
- [ ] **Consolidate duplicated traversal logic.** `update_widget` and
  `set_func_calls` duplicate the caller/callee gathering, blacklist checks, and
  limit logic. Extract a shared helper.
- [ ] **Fix subtree limit accounting.** The `count > self._limit` check appends
  the item *before* checking the limit and increments `count` only for
  non-blacklisted, non-self nodes, so the effective cap drifts from the
  configured value.
- [x] **Replace debug `print()` calls** with Binary Ninja `log_*` APIs for
  limit-reached and unknown-op messages.
  ([calltree.py](calltree.py) `get_callees`, `set_func_calls`, `update_widget`)

## Pending — UX

- [ ] **Persist per-tree filter/depth** across function changes so the view
  doesn't reset while browsing.
- [x] **Indicate truncation in the tree** (e.g. a "… limit reached" node)
  instead of only printing to the log.
- [ ] **Handle recursion cycles beyond direct self-calls.** Only
  `cur_func != cur_func_call` is guarded; mutual recursion (A→B→A) can still
  expand up to the depth limit redundantly.

## Pending — Bug-hunting value (RE / vuln research)

The call tree is a triage surface. These features turn it into a tool for
quickly locating high-value bug candidates in the analyzed binary.

- [x] **Sink highlighting.** Colorize / tag nodes that resolve to dangerous
  sinks (`strcpy`, `memcpy`, `sprintf`, `system`, `exec*`, `malloc`, `free`,
  format-string funcs, `gets`, `scanf`). A configurable `calltree.sinks` regex
  list, rendered with a distinct brush in `BNFuncItem`, immediately flags
  memory-safety and command-injection candidates in the outgoing tree.
- [ ] **Source → sink path mode.** Given a taint *source* (imports like `recv`,
  `read`, `fgets`, `getenv`, `main` argv) and a *sink*, show only tree paths
  that connect them. This is the core "reachable dangerous call" query for
  vuln research. Reuse the existing incoming/outgoing traversal.
- [ ] **Attack-surface roots for incoming tree.** Mark caller-tree roots that
  are exported functions / entry points (`SymbolType.FunctionSymbol` that are
  exported, `_start`, `main`, exports) so a researcher can see *how reachable*
  a suspicious function is from an attacker-controlled boundary.
- [ ] **Per-node risk annotations.** Append lightweight indicators to each node:
  indirect-call count, number of call sites, loop presence, or stack frame
  size. Large frames + memcpy children are classic overflow tells.
- [ ] **Indirect-call awareness.** `get_callees` already resolves
  `MLIL_VAR`/`MLIL_LOAD` via code refs; surface *unresolved* indirect calls as
  a distinct node type — indirect/virtual dispatch is where control-flow bugs
  and type confusion hide.
- [ ] **"Callers of sink" quick action.** One click to pivot the incoming tree
  onto a selected dangerous import and enumerate every function that reaches
  it — the fastest path from "found a bad API" to "found the vulnerable
  caller".
- [ ] **Export current tree** (text / DOT / JSON) so paths can be fed to
  scripts, notes, or diffing across binary versions during patch analysis.
- [x] **Cross-reference count badges.** Show xref counts on nodes to prioritize
  widely-reachable helpers (high blast radius) vs. dead code.

## Quick wins

Low-effort, high-leverage items to tackle first (bug fixes + cheap bug-hunting
value):

1. **Guard double-click `goto_func` and `goto_first_func_use` for `None`
   binary_view / index** — few lines, removes remaining crash paths.
   (Navigation hardening) — **done**
2. **Deterministic caller/callee ordering** — replace `list(set(...))` with a
   sorted list keyed on `start`/name. One-line change, makes the tree stable
   and diffable. — **done**
3. **Replace `print()` with `binaryninja.log_*`** — trivial, and truncation
   warnings become visible in the log console instead of stdout. — **done**
4. **Sink highlighting** — reuse the existing `blacklisted` settings pattern to
   add a `calltree.sinks` regex list and a colored brush in `BNFuncItem`.
   Small, self-contained, and immediately useful for bug triage. — **done**
5. **Truncation node in the tree** — append a visible "… limit reached" item
   instead of only logging, so researchers know results were cut. — **done**
6. **Cross-reference / call-site count in the node label** — data is already on
   the `Function`; just include it in `setText`. — **done**
