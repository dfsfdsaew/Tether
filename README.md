[README.md](https://github.com/user-attachments/files/37003450/README.md)
# Tether (`.tth`)

**Tether** (`.tth`) is a lightweight, object-oriented scripting language built around reactive parent-child class hierarchies (`@belongsto`) that automatically sync state and counters upward.

---

## Features

* **Reactive Class Linking (`@belongsto`):** Connect child classes to parent classes so counter updates automatically propagate upward in real time.
* **Clean Block Syntax:** Explicit `end` block closers, `{brace}` function headers, and `<angle-bracket>` lists and matrices.
* **Built-In Counters:** First-class `counteradd` fields with typed initialization (`.initial_point = 0: int`).
* **Full Control Flow & Error Handling:** `r ... in <...>` loops (`break`, `continue`), `if`/`elif`/`else` with `and`/`or`/`not`, and `try`/`catch` blocks.
* **Zero-Setup Runtime:** Runs on standard Python 3 with both a `.tth` file runner and an interactive `tth>` shell.

---

## Getting Started

### Prerequisites
* **Python 3.8+** (no external libraries required)

### Running a `.tth` File
Save your code in a file ending in `.tth` (for example, `hello.tth`) and run:

```bash
python tether.py hello.tth
```

### Interactive Shell (REPL)
Launch the live `tth>` prompt by running `tether.py` with no file argument:

```bash
python tether.py
```

---

## Syntax Guide

### 1. Output, Input & Comments
```text
# Single-line comment
# Inline or multi-word comment #

name = ask("Enter your name: ")
show("Hello, ", name, "!")
```

### 2. Variables, Booleans & Math
```text
count = 10
price = -4.5
is_active = true
is_empty = false

total = (count * 2) + 5
```

### 3. Lists & Matrices (`<...>`)
Lists and nested matrices use angle brackets (`< >`) and zero-based indexing:

```text
items = <10, 20, 30>
items[0] = 99
items.append(40)

show(items[0])       # Outputs: 99
show(items.len())    # Outputs: 4
last = items.pop()   # Removes and returns 40

matrix = <<1, 2>, <3, 4>>
```

### 4. Conditionals (`if` / `elif` / `else`)
Supports `==`, `!=`, `<`, `>`, `<=`, `>=`, and logical `and`, `or`, `not`:

```text
score = 85

if score >= 90:
    show("Grade: A")
elif score >= 75 and not (score == 80):
    show("Grade: B")
else:
    show("Keep practicing")
end
```

### 5. Loops (`r ... in <...>`)
Iterate over `<...>` sets or list variables using `r`, with full `continue` and `break` support:

```text
r num in <1, 2, 3, 4, 5>:
    if num == 2:
        continue
    end
    if num == 4:
        break
    end
    show("Number: ", num)
end
```

### 6. Functions (`define {name, args}:`)
Functions wrap their name and parameters inside `{ }`:

```text
define {add_numbers, a, b}:
    result = a + b
    return result
end

sum = add_numbers(12, 8)
show("Sum: ", sum)
```

### 7. Linked Classes & Synced Counters (`@belongsto`)
Classes use hyphenated Pascal-case names. When a child class is decorated with `@belongsto <Parent-class>`, incrementing a counter in the child automatically increments the parent's counter too:

```text
class Team-score(self, start_num):
    counteradd "points"
    points.initial_point = start_num: int
end

@belongsto <Team-score>
class Player(self):
    counteradd "player-points"
    player_points.initial_point = 0: int

    define {score_goal, self, amount}:
        player_points += amount
        show("Player points: ", player_points)
    end
end

team = Team-score(0)
p1 = Player()
p1.score_goal(3)

show("Synced Team Score: ", team.points)  # Outputs: Synced Team Score: 3
```

### 8. Error Handling (`try` / `catch`)
Safely catch runtime errors with an optional error variable:

```text
try:
    risky = 10 / 0
catch err:
    show("Caught error: ", err)
end
```

---

## Project Structure

* `tether.py` — Complete lexer, recursive-descent parser, AST evaluator, and CLI/REPL runtime.
* `README.md` — How to use tether.

## License

MIT License — free to use, modify, and share.
