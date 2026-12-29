"""The shape of every step: shared tests and given files, starters that say "Not implemented", module blocks and
recaps, sizes, costs, and no secrets."""

import ast
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXERCISES = ROOT / "course" / "exercises"
HANDS_ON = sorted(path.name for path in EXERCISES.iterdir() if (path / "problem" / "test_main.py").exists())
# Each file in a step stays under this size, so the workshop's editor and the engine's checks handle it.
MAX_FILE_BYTES = 100_000
# Text that looks like a real key or a connection string with a password: Anthropic keys start "sk-ant-", OpenAI keys
# "sk-", and then a long run of letters and digits; a database URL carries a
# password after "user:". Placeholders in tests are short on purpose, and "<password>" is the one a lesson may write.
KEY_PATTERN = re.compile(
    r"sk-(?:ant-|proj-)?[A-Za-z0-9_-]{24,}|(?:postgres(?:ql)?|mysql|kafka)://[^\s:/@]+:(?!<password>@)[^\s@]+@"
)
# The functions the learner writes in each hands-on step. Each one's body in the starter is its docstring and one
# `raise NotImplementedError("Not implemented: <name>")`, and no other function in the starter raises it.
LEARNER_FUNCTIONS = {
    "01": {"contract_problems", "key_problems"},
    "02": {"repeated_lines", "unmatched_lines", "late_events"},
    "10": {"fingerprint", "land", "files_to_read"},
    "12": {"read_text_polars", "read_text_pandas", "cast_by_contract"},
    "14": {"row_problems", "load"},
    "16": {"drift", "version_for", "apply_version"},
    "20": {"to_money", "add", "round_minor", "invoice_total"},
    "22": {"rate_on", "convert"},
    "24": {"to_kg", "volumetric_kg", "chargeable_kg"},
    "26": {"tier_problems", "tier_for", "fuel_percent"},
    "28": {"agreed_price", "check_invoice"},
    "30": {"mark_copies", "resolve"},
    "32": {"normalise_ref", "normalise_postcode", "normalise_carrier", "add_keys"},
    "34": {"relationship", "join_lines"},
    "36": {"candidates", "decide"},
    "40": {"unmatched", "matched_totals", "to_parquet"},
    "42": {"latest", "ties"},
    "44": {"stg_lines_sql", "shipments_sql", "priced_lines_sql"},
    "46": {"line_tests", "shipments_contract"},
    "48": {"latest", "priced", "in_order"},
    "50": {"open_store", "store_event", "consume"},
    "52": {"period", "bounds", "by_period"},
    "54": {"watermark", "status"},
    "56": {"latest", "correct"},
    "58": {"visits", "detention"},
    "60": {"with_lineage", "priced", "trace"},
    "62": {"run_check", "run_checks"},
    "64": {"newest", "alerts"},
    "66": {"admit", "ai_input"},
    "70": {"control_totals", "explain", "ties_out"},
    "72": {"group_of", "explain", "build_report"},
    "74": {"pseudonym", "redact", "for_model"},
    "76": {"keep_until", "expired", "erase"},
    "80": {"criteria_problems", "verdicts", "sign_off"},
    "81": {"land", "contract_for", "row_problem", "consume"},
    "82": {"ask_for_invoice", "grounding_problems", "extract"},
    "83": {"latest_shipments", "join_lines"},
    "84": {"agreed_price", "audit"},
    "85": {"admit", "control_totals", "report"},
    "86": {"model_input", "draft_problems", "send"},
    "87": {"run_golden", "measure", "handover_note"},
}
# Words a module's title never carries: course.json lists only written modules, and the course plan describes the
# ones still to come. The same pattern serves the text check; the words are matched whole, so "Unplanned" passes.
NOT_WRITTEN = re.compile(r"\b(planned|coming\s+soon)\b", re.IGNORECASE)


def course():
    return json.loads((ROOT / "course" / "course.json").read_text(encoding="utf-8"))


def listed_steps():
    return [step for module in course()["modules"] for exercise in module["exercises"] for step in exercise["steps"]]


def lab(step):
    return json.loads((EXERCISES / step / "lab.json").read_text(encoding="utf-8"))


def test_every_listed_step_that_is_not_a_recap_has_tests():
    recaps = [step for step in listed_steps() if lab(step).get("isRecap")]
    assert sorted(set(listed_steps()) - set(recaps)) == HANDS_ON


def test_each_module_owns_its_block_of_ids_and_ends_with_its_recap():
    for number, module in enumerate(course()["modules"]):
        assert module["title"].startswith(f"Module {number} · "), module["title"]
        steps = [step for exercise in module["exercises"] for step in exercise["steps"]]
        assert steps, module["title"]
        assert not NOT_WRITTEN.search(module["title"]), module["title"]
        assert all(step[0] == str(number) for step in steps), module["title"]
        assert steps == sorted(steps) and steps[-1] == f"{number}9", module["title"]
        assert lab(steps[-1]).get("isRecap") is True


@pytest.mark.parametrize("step", HANDS_ON)
def test_problem_and_solution_share_their_tests_and_given_files(step):
    problem, solution = EXERCISES / step / "problem", EXERCISES / step / "solution"
    assert sorted(path.name for path in problem.iterdir() if path.is_file()) == sorted(
        path.name for path in solution.iterdir() if path.is_file()
    )
    for path in problem.iterdir():
        if path.is_file() and path.name != "main.py":
            assert path.read_bytes() == (solution / path.name).read_bytes(), f"{step}: {path.name}"


PREFIX = "Not implemented: "


def not_implemented_name(function):
    """The name in a body that is only a docstring and `raise NotImplementedError("Not implemented: <name>")`."""
    body = function.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    if len(body) != 1 or not isinstance(body[0], ast.Raise) or not isinstance(body[0].exc, ast.Call):
        return None
    call = body[0].exc
    if getattr(call.func, "id", None) != "NotImplementedError" or len(call.args) != 1 or call.keywords:
        return None
    message = call.args[0].value if isinstance(call.args[0], ast.Constant) else None
    if not isinstance(message, str) or not message.startswith(PREFIX):
        return None
    return message[len(PREFIX) :]


def functions_in(source):
    tree = ast.parse(source)
    return {node.name: node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}


def functions(path):
    return functions_in(path.read_text(encoding="utf-8"))


def starter_function(body):
    return functions_in(f'def key_problems(rows, key):\n    """Doc."""\n    {body}\n')["key_problems"]


@pytest.mark.parametrize(
    "body",
    [
        'raise NotImplementedError("key_problems")',
        'raise NotImplementedError("not implemented: key_problems")',
        'raise NotImplementedError("Not implemented:key_problems")',
        'raise ValueError("Not implemented: key_problems")',
        'raise NotImplementedError("Not implemented: key_problems")\n    return []',
    ],
)
def test_a_starter_body_without_the_exact_message_is_not_counted(body):
    assert not_implemented_name(starter_function(body)) is None


def test_the_exact_message_is_counted():
    body = 'raise NotImplementedError("Not implemented: key_problems")'
    assert not_implemented_name(starter_function(body)) == "key_problems"


def test_every_hands_on_step_lists_its_learner_functions():
    assert sorted(LEARNER_FUNCTIONS) == HANDS_ON


@pytest.mark.parametrize("step", HANDS_ON)
def test_every_learner_function_says_not_implemented_in_the_starter_and_is_written_in_the_solution(step):
    starter = functions(EXERCISES / step / "problem" / "main.py")
    solution = functions(EXERCISES / step / "solution" / "main.py")
    expected = LEARNER_FUNCTIONS[step]
    for name in expected:
        assert name in starter and not_implemented_name(starter[name]) == name, f"{step}: {name} in the starter"
        assert name in solution and not_implemented_name(solution[name]) is None, f"{step}: {name} in the solution"
    raising = {name for name, node in starter.items() if not_implemented_name(node) is not None}
    assert raising == expected, f"{step}: the starter's unwritten functions are {sorted(raising)}"


@pytest.mark.parametrize("step", HANDS_ON)
def test_starter_and_solution_differ_only_inside_the_functions_to_write(step):
    # Everything given (models, loaders, data, the functions written for the learner) is the same in both.
    def given(variant):
        tree = ast.parse((EXERCISES / step / variant / "main.py").read_text(encoding="utf-8"))
        return [ast.dump(node) for node in tree.body if getattr(node, "name", None) not in LEARNER_FUNCTIONS[step]]

    assert given("problem") == given("solution")


@pytest.mark.parametrize("step", HANDS_ON)
def test_every_hands_on_step_has_its_own_pytest_ini(step):
    # Without its own config, pytest in a step's folder would take the repository's pyproject.toml settings instead.
    for variant in ("problem", "solution"):
        ini = EXERCISES / step / variant / "pytest.ini"
        assert ini.is_file(), f"{step}/{variant} has no pytest.ini"
        assert ini.read_text(encoding="utf-8").splitlines()[:2] == ["[pytest]", "addopts = --tb=short"], ini


def test_every_file_in_a_step_is_under_the_size_limit():
    for path in EXERCISES.rglob("*"):
        if path.is_file() and not any(part.startswith((".", "__")) for part in path.relative_to(EXERCISES).parts):
            assert path.stat().st_size < MAX_FILE_BYTES, path.relative_to(ROOT)


def test_the_key_pattern_finds_a_key_and_not_a_placeholder():
    assert KEY_PATTERN.search("sk-ant-" + "a1B2" * 8)
    assert not KEY_PATTERN.search("sk-ant-test-0000")
    assert KEY_PATTERN.search("postgresql://auditor:" + "s3cret@localhost/freight")
    assert not KEY_PATTERN.search("postgresql://auditor:<password>@localhost/freight")


def test_no_file_holds_something_that_looks_like_a_real_key():
    for folder in ("course/exercises", "docs", "tests"):
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in {
                ".py",
                ".json",
                ".jsonl",
                ".csv",
                ".md",
                ".ini",
                ".toml",
                ".sql",
                ".yml",
            }:
                assert not KEY_PATTERN.search(path.read_text(encoding="utf-8")), path.relative_to(ROOT)


CLIENTS = {"Anthropic", "AsyncAnthropic", "OpenAI", "AsyncOpenAI"}


def call_name(node):
    return node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)


def clients_that_can_reach_out(source):
    """Each SDK client built without both an explicit key and a fake transport: such a client looks for keys on the
    computer and talks to the real service. The http_client it is
    given counts as fake only when it is itself built with a MockTransport, directly or through variables assigned
    from one. A variable counts only when the file gives that name a value exactly once, with a plain `name = ...`:
    a name given a value twice (`c = fake` then `c = real`), or in two places such as a function and the module, could
    be the real client when it is used, so it does not count."""
    tree = ast.parse(source)
    bindings: dict[str, int] = {}
    assigned: dict[str, ast.expr] = {}

    def bind(name):
        bindings[name] = bindings.get(name, 0) + 1

    for node in ast.walk(tree):
        # Every way Python gives a name a value: assignments of all kinds, loop and with targets, :=, del, imports,
        # parameters, def and class, except ... as, global and nonlocal, and match patterns.
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bind(node.id)
        elif isinstance(node, ast.arg):
            bind(node.arg)
        elif isinstance(node, ast.alias):
            bind(node.asname or node.name.split(".")[0])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bind(node.name)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bind(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            for name in node.names:
                bind(name)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            bind(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            bind(node.rest)
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            assigned[node.targets[0].id] = node.value

    def fake(expr, seen=frozenset()):
        if isinstance(expr, ast.Call):
            if call_name(expr) == "MockTransport":
                return True
            values = [*expr.args, *(keyword.value for keyword in expr.keywords)]
            return any(fake(value, seen) for value in values)
        if isinstance(expr, ast.Name) and expr.id not in seen and bindings.get(expr.id) == 1 and expr.id in assigned:
            return fake(assigned[expr.id], seen | {expr.id})
        return False

    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and call_name(node) in CLIENTS:
            keywords = {keyword.arg: keyword.value for keyword in node.keywords}
            if "api_key" not in keywords or "http_client" not in keywords or not fake(keywords["http_client"]):
                found.append(f"{call_name(node)} on line {node.lineno}")
    return found


def test_the_client_check_finds_a_client_with_no_fake_key_or_transport():
    assert clients_that_can_reach_out("import anthropic\nanthropic.Anthropic()") == ["Anthropic on line 2"]
    assert clients_that_can_reach_out("OpenAI(api_key='test-key-not-real')") == ["OpenAI on line 1"]
    fake = "fake = httpx2.Client(transport=httpx2.MockTransport(answer))\n"
    assert clients_that_can_reach_out(fake + "AsyncAnthropic(api_key='k', http_client=fake)") == []
    # A real HTTP client is not a fake transport.
    assert clients_that_can_reach_out("Anthropic(api_key='k', http_client=httpx2.Client())") == ["Anthropic on line 1"]
    # A MockTransport elsewhere in the file does not make an unrelated client fake.
    unrelated = "unused = httpx2.MockTransport(handler)\nOpenAI(api_key='k', http_client=httpx2.Client())"
    assert clients_that_can_reach_out(unrelated) == ["OpenAI on line 2"]
    # A transport kept in its own variable still counts, and so does one built inline.
    via = "t = httpx2.MockTransport(h)\nc = httpx2.Client(transport=t)\nOpenAI(api_key='k', http_client=c)"
    assert clients_that_can_reach_out(via) == []
    inline = "Anthropic(api_key='k', http_client=httpx2.Client(transport=httpx2.MockTransport(h)))"
    assert clients_that_can_reach_out(inline) == []
    # A name that is given a value twice could be the real client by the time it is used: it is not a fake.
    fake_c = "c = httpx2.Client(transport=httpx2.MockTransport(h))\n"
    reassigned = fake_c + "c = httpx2.Client()\nOpenAI(api_key='k', http_client=c)"
    assert clients_that_can_reach_out(reassigned) == ["OpenAI on line 3"]
    swapped = (
        "t = httpx2.MockTransport(h)\nt = httpx2.HTTPTransport()\n"
        "OpenAI(api_key='k', http_client=httpx2.Client(transport=t))"
    )
    assert clients_that_can_reach_out(swapped) == ["OpenAI on line 3"]
    # The same name in a function and in the module is two variables, so which one a call means is not clear.
    scoped = fake_c + "def make():\n    c = httpx2.Client()\n    return OpenAI(api_key='k', http_client=c)"
    assert clients_that_can_reach_out(scoped) == ["OpenAI on line 4"]
    looped = (
        "for c in (httpx2.Client(transport=httpx2.MockTransport(h)), httpx2.Client()):\n"
        "    OpenAI(api_key='k', http_client=c)"
    )
    assert clients_that_can_reach_out(looped) == ["OpenAI on line 2"]
    # A fake that is given its value once, and only once, still counts.
    once = fake_c + "OpenAI(api_key='k', http_client=c)"
    assert clients_that_can_reach_out(once) == []


KEY_READ = re.compile(r"""(?:environ(?:\.get)?\(?\[?|getenv\()\s*["'](?:ANTHROPIC|OPENAI)_[A-Z_]+""")


def reads_a_provider_key(source):
    """True when the code reads a provider's key from the environment: os.environ[...], .get(...) or os.getenv(...)."""
    return bool(KEY_READ.search(source))


def test_the_key_read_check_finds_every_way_of_reading_the_environment():
    assert reads_a_provider_key('os.environ["ANTHROPIC_API_KEY"]')
    assert reads_a_provider_key("os.environ.get('OPENAI_API_KEY')")
    assert reads_a_provider_key('os.getenv("ANTHROPIC_AUTH_TOKEN")')
    assert not reads_a_provider_key('os.getenv("COURSE_CHAT_MODEL")')


def test_a_step_that_can_reach_a_real_service_says_it_can_cost_money():
    # A step whose code reads a provider's key from the environment, or builds a client that can find one itself,
    # declares "paid-optional", so the workshop shows a notice before anything is called.
    for step in HANDS_ON:
        for variant in ("problem", "solution"):
            for path in sorted((EXERCISES / step / variant).glob("*.py")):
                source = path.read_text(encoding="utf-8")
                reads_a_key = reads_a_provider_key(source)
                reaches_out = reads_a_key or clients_that_can_reach_out(source)
                if reaches_out:
                    cost = lab(step).get("cost")
                    kind = cost.get("kind") if isinstance(cost, dict) else cost
                    assert kind == "paid-optional", f"{step} {variant}/{path.name}: {reaches_out}"


def test_the_opening_has_its_three_paragraphs_in_both_places():
    for path in (EXERCISES / "01" / "README.md", EXERCISES / "README.md"):
        text = path.read_text(encoding="utf-8")
        for start in ("**The goal.**", "**The main terms.**", "**Where this course fits.**"):
            assert start in text, f"{path.relative_to(ROOT)}: {start}"


PORTFOLIO = "https://github.com/IcodeNet/icode-logistics-invoice-auditor"


def test_the_readme_opens_with_the_goal_what_we_build_and_why():
    opening = (ROOT / "README.md").read_text(encoding="utf-8").split("\n## ")[0]
    for start in ("- **Goal:**", "- **What we build:**", "- **Why:**"):
        assert start in opening, start
    assert PORTFOLIO in opening


def test_step_0_1_states_the_goal_with_the_portfolio_repository():
    text = (EXERCISES / "01" / "README.md").read_text(encoding="utf-8")
    goal = text.split("**The goal.**", 1)[1].split("\n\n", 1)[0]
    assert PORTFOLIO in goal


@pytest.mark.parametrize("step", HANDS_ON)
def test_every_given_json_file_says_it_is_invented(step):
    for path in sorted((EXERCISES / step / "problem").glob("*.json")):
        about = json.loads(path.read_text(encoding="utf-8")).get("_about", "")
        assert about.startswith("Invented"), f"{step}: {path.name} has no _about note that starts 'Invented'"


DBT_STEPS = sorted(path.parent.parent.name for path in EXERCISES.glob("*/solution/dbt_project.yml"))


def test_the_dbt_steps_are_the_ones_the_plan_names():
    assert DBT_STEPS == ["44", "46"]


@pytest.mark.parametrize("step", DBT_STEPS)
def test_every_dbt_project_runs_offline_with_its_profile_in_the_step(step):
    # No usage statistics are sent, no packages are downloaded, and the profile is the step's own file, which names a
    # local DuckDB file: no host, no password, nothing in the learner's home folder.
    for variant in ("problem", "solution"):
        folder = EXERCISES / step / variant
        project = (folder / "dbt_project.yml").read_text(encoding="utf-8")
        assert "send_anonymous_usage_stats: false" in project
        assert not (folder / "packages.yml").exists() and not (folder / "dependencies.yml").exists()
        settings = [
            line.split(":")[0].strip()
            for line in (folder / "profiles.yml").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        assert "type" in settings and "path" in settings
        assert not {"host", "port", "user", "password"} & set(settings), settings
        main = (folder / "main.py").read_text(encoding="utf-8")
        assert '"--profiles-dir", str(HERE)' in main and '"DO_NOT_TRACK": "1"' in main


def test_steps_8_2_to_8_8_give_step_7_3s_redaction_byte_for_byte():
    # The capstone (common.py, from step 8.2 on) redacts with step 7.3's own pattern and functions, so a fix
    # there is made here too.
    def parts(step, name="main.py"):
        source = (EXERCISES / step / "solution" / name).read_text(encoding="utf-8")
        found = {}
        for node in ast.parse(source).body:
            if isinstance(node, ast.FunctionDef):
                name = node.name
            elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
            else:
                continue
            if name in {"PHONE", "PHONE_PLACEHOLDER", "pseudonym", "redact"}:
                found[name] = ast.get_source_segment(source, node)
        return found

    assert len(parts("74")) == 4
    for step in ("81", "82", "83", "84", "85", "86", "87"):
        assert parts(step, "common.py") == parts("74"), step


def text_files():
    for folder in ("course/exercises", "docs", "tests", "README.md", "AGENTS.md"):
        base = ROOT / folder
        for path in [base] if base.is_file() else base.rglob("*"):
            if (
                path.is_file()
                and path.suffix in {".py", ".json", ".md", ".ini", ".toml", ".txt"}
                and "__pycache__" not in path.parts
            ):
                yield path


def test_no_text_names_a_course_or_module_planned_or_coming_soon():
    # The wording rule in AGENTS.md: never "planned" or "coming soon"; link the course, module or step instead.
    # The root AGENTS.md and this file state the rule, so they are the only files that may hold the words.
    exempt = {ROOT / "AGENTS.md", ROOT / "tests" / "test_steps.py"}
    for path in text_files():
        if path in exempt:
            continue
        assert not NOT_WRITTEN.search(path.read_text(encoding="utf-8")), path.relative_to(ROOT)
