from contracts import page


def test_the_greeting_uses_the_first_name():
    assert page.greeting("Nimal Perera").startswith("## Hello, Nimal\n")
