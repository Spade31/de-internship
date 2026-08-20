# Python Fundamentals & Data Handling Theory

---

## 1. Types, Variables, F-Strings & Truthiness

### Dynamic Typing & Variable References
* **Dynamic Typing:** Python determines data types at runtime automatically; variables do not require explicit type declarations (`int`, `float`, `str`, `bool`, `list`, `dict`, `set`, `tuple`, `NoneType`).
* **Object References:** Variables in Python do not hold the actual values in fixed memory slots; they act as named references (labels) pointing to objects stored in heap memory.
* **In-Place Assignment:** Python allows tuple unpacking for parallel assignment and variable swapping without requiring an intermediary temporary variable (`a, b = b, a`).
* **Type Casting:** Input and flat-file parsing operations default to strings, requiring explicit type conversion functions (`float()`, `int()`, `str()`, `bool()`) to perform mathematical operations.

### F-Strings (Formatted String Literals)
* **Evaluation at Runtime:** Prefixed with `f` or `F`, expressions inside `{}` are evaluated dynamically within the local/global scope.
* **Precision & Specifiers:** Suffix format specifiers control how values render:
  * Float rounding and decimal padding (e.g., `:.2f`).
  * Integer zero-padding (e.g., `:02d`).
  * Column alignment and spacing (e.g., `:<10` for left-aligned, `:>10` for right-aligned).

### Truthiness & Boolean Evaluation
* **Inherent Truth Value:** Every object in Python evaluates to either `True` or `False` when passed to `bool()` or used in control flow conditions (`if`, `while`).
* **Falsy Values:**
  * Constants: `False`, `None`.
  * Numeric zeroes: `0`, `0.0`, `0j`.
  * Empty sequences and collections: `""`, `[]`, `()`, `{}`, `set()`, `range(0)`.
* **Truthy Values:** Any non-zero number, non-empty string, or non-empty container.
* **Short-Circuit Logic:**
  * `or` returns the first operand if it is truthy; otherwise, it evaluates and returns the second operand (used for default fallbacks).
  * `and` returns the first operand if it is falsy; otherwise, it evaluates and returns the second operand.

---

## 2. Reading & Writing Files (CSV & JSON)

### CSV Handling (Flat Data)
* **Data Format:** Comma-Separated Values represent two-dimensional, tabular data where rows correspond to lines and columns correspond to delimited fields.
* **Data Loss / String Default:** CSV is a plain-text format with no metadata describing types. All parsed numbers, timestamps, and booleans enter Python strictly as `str`.
* **Dictionary Mapping (`csv.DictReader` & `csv.DictWriter`):**
  * `DictReader` parses the first row as field names and yields each subsequent row as an ordered dictionary mapping header names to string values.
  * `DictWriter` requires predefined field names and maps dictionary keys directly into ordered, comma-separated row text.
* **Line Termination (`newline=""`):** Opening CSV files with `newline=""` disables the Python universal newline translation, preventing unwanted blank lines caused by platform-dependent line endings (`\r\n` vs `\n`).

### JSON Handling (Hierarchical Data)
* **Data Format:** JavaScript Object Notation structures data into hierarchical trees composed of key-value maps (objects) and ordered sequences (arrays).
* **Native Type Preservation:** Unlike CSV, JSON natively preserves basic primitive types (`string`, `number`, `boolean`, `null`, `array`, `object`), mapping directly to Python's `str`, `int`/`float`, `bool`, `None`, `list`, and `dict`.
* **Serialization vs Deserialization:**
  * **Serialization (Encoding):** Converting in-memory Python structures into JSON format. Handled by `json.dump` (to file streams) and `json.dumps` (to string objects).
  * **Deserialization (Decoding):** Parsing JSON-formatted text into Python native types. Handled by `json.load` (from file streams) and `json.loads` (from string objects).

---

## 3. Modules, Imports & Execution Guards

### Modular Architecture
* **Module Definition:** Any `.py` file functions as a module containing functions, classes, and variables that can be imported by other files.
* **Namespace Isolation:** Modules establish distinct namespaces, preventing naming collisions between scripts.
* **Import Resolution:**
  * `import module` loads the entire file and binds the module name to its namespace.
  * `from module import item` extracts a specific definition directly into the current file's namespace.
  * `import module as alias` binds the module namespace to an alternative identifier.

### The `__name__ == '__main__'` Entry Guard
* **Interpreter Assignment:** Whenever Python executes a source file, it automatically sets the special built-in string variable `__name__` before executing any code.
* **Direct Script Execution:** If the file is invoked directly from the terminal (e.g., `python script.py`), the interpreter sets `__name__ = "__main__"`.
* **Imported Execution:** If the file is imported by another module (e.g., `import script`), the interpreter sets `__name__ = "script"` (matching the module's file name).
* **Architectural Purpose:**
  * **Side-Effect Prevention:** Guards executable top-level logic (e.g., CLI commands, print statements, benchmarks) from running automatically when other scripts or automated test frameworks (`pytest`, `unittest`) import definitions from the module.
  * **Dual-Use Code:** Allows a single Python file to serve simultaneously as an importable library of reusable functions and as an executable standalone program.