# Calltree — Architecture

Calltree is a Binary Ninja UI plugin that renders **incoming** (callers) and
**outgoing** (callees) call trees for the function currently under the cursor.
It appears as a sidebar widget and supports multiple, independently pinned
tree views.

## Overview

```mermaid
graph TD
    A[__init__.py] -->|UI enabled| B[init.py]
    B --> C[CalltreeSidebarWidgetType]
    C --> D[CalltreeSidebarWidget]
    D --> E[CalltreeWidget]
    E --> F1[CurrentFunctionNameLayout]
    E --> F2["in_calltree: CallTreeLayout"]
    E --> F3["out_calltree: CallTreeLayout"]
    F2 --> G[CallTreeUtilLayout]
    F3 --> G
    F2 --> H[BNFuncItem]
    F3 --> H
    B --> I[demangle.py]
    F2 --> I
    F3 --> I
```

## Module Layout

| File | Responsibility |
| --- | --- |
| [`__init__.py`](__init__.py) | Entry point. Only imports `init` when Binary Ninja UI is enabled. |
| [`init.py`](init.py) | Plugin registration: settings, sidebar widget type, sidebar widget, pinning, and view/location change handling. |
| [`calltree.py`](calltree.py) | Core UI + call-graph traversal logic (tree models, layouts, navigation). |
| [`demangle.py`](demangle.py) | Symbol name demangling helper (MSVC and GNU v3). |
| [`plugin.json`](plugin.json) | Plugin metadata for the Binary Ninja plugin manager. |

## Runtime Registration Flow

1. Binary Ninja imports [`__init__.py`](__init__.py). If the UI is enabled
   (`binaryninja.core_ui_enabled()`), it imports [`init.py`](init.py).
2. [`init.py`](init.py) registers the `calltree` settings group and all
   settings (depths, limits, blacklists) via `Settings().register_setting`.
3. `CalltreeSidebarWidgetType` is registered through
   `Sidebar.addSidebarWidgetType`, adding the Calltree icon to the sidebar.
4. When the sidebar becomes visible for a `BinaryView`,
   `CalltreeSidebarWidgetType.createWidget` builds a `CalltreeSidebarWidget`.

## Component Responsibilities

### init.py

- **Settings registration** — Registers the `calltree` group and settings:
  - `calltree.in_depth` / `calltree.out_depth` — initial recursion depth for
    incoming/outgoing trees (default 5).
  - `calltree.pin_name_len` — max characters shown on a pinned tab label.
  - `calltree.limit` — max number of items per (sub)tree (default 1000).
  - `calltree.blacklisted` — regex list of functions that are shown but **not
    expanded**.
  - `calltree.hard_blacklist` — regex list of functions **not processed at
    all**.
- **`ScrollLabel`** — A scrollable bold `QLabel` inside a `QScrollArea`
  (helper widget).
- **`CalltreeSidebarWidget`** — The top-level sidebar widget. Owns a
  `QTabWidget` with a persistent "Current" tab (a `CalltreeWidget`) plus any
  pinned tabs. Responsibilities:
  - `pin_current_tab` — snapshots the current function into a new
    `CalltreeWidget` tab (rebuilt via `update_widget`, since deep copy of the
    tree isn't currently done).
  - `remove_current_tab` — removes the active pinned tab (never index 0).
  - `notifyViewLocationChanged` — the main driver: on cursor moves, resolves
    the current function, applies skip-update logic, and refreshes the current
    tab's trees and function label.
  - `notifyViewChanged` — updates the active `BinaryView` reference on all
    sub-layouts when the view frame changes.
- **`CalltreeSidebarWidgetType`** — Provides the sidebar icon and the
  `createWidget` factory.

### calltree.py

- **`CalltreeWidget`** — Container `QWidget` combining a
  `CurrentFunctionNameLayout` with two `CallTreeLayout` instances
  (`in_calltree` for callers, `out_calltree` for callees). Reads initial depth,
  blacklist, and limit values from settings.
- **`CurrentFunctionNameLayout`** — Read-only `QTextEdit` showing the current
  function name; clicking it navigates to that function (`goto_func`).
- **`CallTreeUtilLayout`** — Per-tree controls: a filter `QLineEdit`,
  expand (`+`) / collapse (`-`) buttons, and a depth `QSpinBox`. Changing the
  spinbox updates `func_depth` and rebuilds the tree.
- **`CallTreeLayout`** — The heart of a single tree view. Wraps a `QTreeView`
  backed by a `QStandardItemModel` and a `QSortFilterProxyModel` (for
  recursive filtering). Key behaviors:
  - `is_caller` flag selects direction (callers vs. callees).
  - `get_callees` — resolves outgoing calls from a function's MLIL call sites,
    handling `MLIL_IMPORT`, `MLIL_CONST_PTR`, and indirect
    `MLIL_VAR` / `MLIL_LOAD` (via code refs) operations.
  - `set_func_calls` — recursively populates the tree up to `func_depth`,
    respecting `limit`, `blacklist` (skip expansion) and `hard_blacklist`
    (skip entirely), and avoiding self-recursion.
  - `update_widget` — clears and rebuilds the tree from the current function's
    direct callers/callees.
  - `goto_first_func_use` — single click navigates to the call site linking the
    clicked node to its parent (matched via `call_sites` + `get_callees`).
  - `goto_func` — double click navigates directly to the function/symbol.
  - `skip_update` — flag telling the parent widget to not rebuild the tree on
    the next location change (used after in-tree navigation).
- **`BNFuncItem`** — A `QStandardItem` wrapping a `Function` (or `CoreSymbol`).
  Colors regular functions vs. imports using theme colors and shows the
  demangled name.

### demangle.py

- **`demangle_name(bv, function_name)`** — Attempts MSVC (`demangle_ms`) then
  GNU v3 (`demangle_gnu3`) demangling, returning the qualified name or the
  original name on failure.

## Data Flow: Cursor Move → Tree Update

```mermaid
sequenceDiagram
    participant BN as Binary Ninja
    participant SW as CalltreeSidebarWidget
    participant CW as CalltreeWidget
    participant CL as CallTreeLayout
    participant M as QStandardItemModel

    BN->>SW: notifyViewLocationChanged(view, location)
    SW->>SW: cur_func = location.getFunction()
    alt no function / skip_update set
        SW->>CL: clear() or reset skip_update
    else
        SW->>CW: set current function name (demangled)
        SW->>CL: in_calltree.update_widget(cur_func)
        SW->>CL: out_calltree.update_widget(cur_func)
        CL->>CL: get callers / get_callees()
        CL->>CL: set_func_calls() recurse to func_depth
        CL->>M: append BNFuncItem rows
        CL->>CL: expand_all()
    end
```

## Direction Semantics

- **Incoming Calls** (`is_caller = True`): nodes are the function's `callers`;
  the tree expands *upward* toward entry points.
- **Outgoing Calls** (`is_caller = False`): nodes come from `get_callees`; the
  tree expands *downward* toward leaf functions.

Navigation to a call site (`goto_first_func_use`) resolves the (caller, callee)
pair according to `is_caller` before scanning the caller's `call_sites`.

## Safeguards

- **Depth limiting** (`func_depth`) prevents unbounded recursion; adjustable
  per-tree via the spinbox or globally via settings.
- **Item limit** (`calltree.limit`) caps items per (sub)tree to avoid UI
  hangs on large binaries.
- **Blacklist / hard blacklist** regexes prune noisy library/runtime helpers.
- **Self-recursion guard** (`cur_func != cur_func_call`) avoids infinite loops.

## Known TODOs (from source)

- `CurrentFunctionNameLayout.goto_func` matches by name only; it should also
  verify the address.
- `pin_current_tab` rebuilds trees instead of deep-copying the existing model.
