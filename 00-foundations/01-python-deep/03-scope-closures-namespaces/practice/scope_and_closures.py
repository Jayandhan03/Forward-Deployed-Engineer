"""Scope, closures and namespaces: LEGB lookup, global/nonlocal, closures, and the late-binding loop bug.

Name lookup order: Local -> Enclosing function(s) -> Global (module) -> Builtins.
Run:  python scope_and_closures.py   (stdlib only)
"""

import builtins

x = "global"


def outer():
    x = "enclosing"
    def inner():
        return x                              # no local x -> finds the enclosing one (E before G)
    return inner()


def local_shadow():
    x = "local"                               # assignment makes x LOCAL for the whole function body
    return x


def unbound():
    try:
        print(x)                              # looks local (assigned below) but not yet bound
        x = 1
    except UnboundLocalError as e:
        return str(e)


counter = 0
def bump_global():
    global counter                            # without this, `counter += 1` would be UnboundLocalError
    counter += 1


def make_counter():
    n = 0
    def inc():
        nonlocal n                            # rebind the enclosing variable
        n += 1
        return n
    return inc                                # inc "closes over" n; n lives on after make_counter returns


if __name__ == "__main__":
    print("1. LEGB:", outer(), "|", local_shadow(), "| module-level x still:", x)
    print("2. UnboundLocalError:", unbound())
    bump_global(); bump_global()
    print("3. global:", counter, "(use sparingly: prefer passing values or classes)")

    c1, c2 = make_counter(), make_counter()
    print("4. closures keep private state:", c1(), c1(), c1(), "| separate instance:", c2())
    print("   captured cell:", c1.__closure__[0].cell_contents, "| names:", c1.__code__.co_freevars)

    print("\n5. THE closure bug: late binding (closures capture the VARIABLE, not its value at that moment)")
    funcs = [lambda: i for i in range(3)]
    print("   lambda: i      ->", [f() for f in funcs], "(all see the final i)")
    funcs = [lambda i=i: i for i in range(3)]
    print("   lambda i=i: i  ->", [f() for f in funcs], "(default arg freezes the value)")
    from functools import partial
    print("   partial        ->", [partial(lambda i: i, i)() for i in range(3)])

    print("\n6. comprehension variables don't leak, loop variables do")
    [j for j in range(3)]
    for k in range(3):
        pass
    print("   'j' defined:", "j" in globals(), "| 'k' defined:", "k" in globals(), "->", k)

    print("\n7. namespaces are just dicts you can inspect")
    def f(a, b=2):
        z = 3
        return locals()
    print("   locals():", f(1), "| 'print' lives in builtins:", hasattr(builtins, "print"), "| globals has __name__:", "__name__" in globals())
    print("   shadowing a builtin breaks it:", end=" ")
    list_backup = list
    list = [1]                                # noqa: A001 -- don't do this
    try:
        list("abc")
    except TypeError as e:
        print(e)
    finally:
        list = list_backup

    print("\n8. class bodies are NOT enclosing scopes for methods")
    class K:
        val = 10
        def get(self):
            try:
                return val                    # noqa: F821 -- unqualified name doesn't see class attributes
            except NameError:
                return self.val
    print("  ", K().get(), "(use self.val / K.val)")

    print("\nUses of closures: decorators, callbacks with config, factories, memoization state. If state grows, use a class.")
    print("Rules: avoid global | nonlocal only when needed | bind loop variables with default args or partial | don't shadow builtins.")
