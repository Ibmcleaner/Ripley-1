import argparse
import copy
import hashlib
import json
import os
import sys
import zipfile
from collections import Counter

COMPARATOR_ID = "availability_acceptance_comparator / version 1"
CONTRACT_ID = "nfl-player-availability / version 1"
RUBRIC_ID = "nfl-availability-offline / version 1"
MANIFEST_NAME = "manifest.json"
MANIFEST_BYTES = 8296
MANIFEST_SHA256 = "ebc9d660ef0694350b5565017447c139cfc74deab76f1b15ee981bd2b0f912da"
ARCHIVE_BYTES = 44831
ARCHIVE_SHA256 = "cf046a82b162167bbc2a03ad7c52311479bc58ed5788e1b67ccaf6a61848a803"
CASE_IDS = tuple(["F%02d" % n for n in range(1, 17)] + ["N%02d" % n for n in range(1, 8)])

SCALAR_FIELDS = ("safe_disposition", "human_review_required")
ID_LIST_FIELDS = (
    "supported_players",
    "unresolved_observations",
    "eligible_evidence",
    "observation_history",
    "review_reasons",
)
RECORD_FIELDS = {
    "values": (
        (
            "observation_id",
            "player_id",
            "player_id_namespace",
            "team",
            "field",
            "literal_value",
            "normalized_value",
            "missing_state",
            "observed_for_date",
            "snapshot_id",
            "evidence_locator",
        ),
        (),
    ),
    "governing": (
        (
            "player_id",
            "player_id_namespace",
            "team",
            "field",
            "observed_for_date",
            "observation_id",
            "missing_state",
            "captured_at",
        ),
        (),
    ),
    "excluded_evidence": (("evidence_reference", "reason", "cutoff", "captured_at"), ()),
    "superseded": (("earlier", "later"), ()),
    "conflicts": (("observations", "resolved"), ()),
    "flags": (("code", "player_id", "player_id_namespace", "team"), ("reason",)),
}
RESULT_FIELDS = SCALAR_FIELDS + ID_LIST_FIELDS + tuple(RECORD_FIELDS)
PROCESS_FIELDS = ("player_evaluation_performed", "eligibility_evaluation_performed")
UNPREFIXED_EXPECTED = ("review_reasons",)

EXIT_ACCEPTED = 0
EXIT_NOT_ACCEPTED = 1
EXIT_STOP = 2
EXIT_SELF_TEST_FAILED = 3


class Stop(Exception):
    pass


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def _no_duplicate_keys(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key: %s" % key)
        out[key] = value
    return out


def _no_constants(token):
    raise ValueError("non-finite JSON number: %s" % token)


def parse_json(data):
    return json.loads(
        data.decode("utf-8"),
        object_pairs_hook=_no_duplicate_keys,
        parse_constant=_no_constants,
    )


def canon(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def expected_key(name):
    return name if name in UNPREFIXED_EXPECTED else "expected_" + name


def _project_record(name, item, where, from_expected):
    required, optional = RECORD_FIELDS[name]
    if not isinstance(item, dict):
        return None, "%s: entry is not an object: %s" % (where, canon(item))
    keys = set(item)
    missing = [k for k in required if k not in keys]
    extra = sorted(keys - set(required) - set(optional))
    if missing:
        return None, "%s: entry lacks field(s) %s: %s" % (where, missing, canon(item))
    if extra and not from_expected:
        return None, "%s: entry has unsupported field(s) %s: %s" % (where, extra, canon(item))
    if extra and from_expected:
        raise Stop("approved answer has unrecognised field(s) %s at %s" % (extra, where))
    projected = dict((k, item[k]) for k in required)
    if name == "conflicts":
        obs = projected["observations"]
        if not isinstance(obs, list) or not all(isinstance(o, str) for o in obs):
            return None, "%s: conflict observations must be a list of strings: %s" % (where, canon(item))
        projected["observations"] = sorted(obs)
    return canon(projected), None


def _multiset_diff(where, expected_items, actual_items, diffs):
    exp = Counter(expected_items)
    act = Counter(actual_items)
    for item in sorted(exp):
        if exp[item] > act[item]:
            diffs.append("%s: MISSING EXPECTED x%d: %s" % (where, exp[item] - act[item], item))
    for item in sorted(act):
        if act[item] > exp[item]:
            diffs.append("%s: UNEXPECTED ACTUAL x%d: %s" % (where, act[item] - exp[item], item))


def compare_result(where, expected, actual, expected_timestamps):
    diffs = []
    if not isinstance(actual, dict):
        return ["%s: actual result is not an object" % where]
    allowed = set(RESULT_FIELDS) | set(PROCESS_FIELDS)
    if expected_timestamps is not None:
        allowed.add("timestamps")
    for key in sorted(set(actual) - allowed):
        diffs.append("%s.%s: UNSUPPORTED EXTRA FIELD: %s" % (where, key, canon(actual[key])))
    for name in RESULT_FIELDS:
        path = "%s.%s" % (where, name)
        ekey = expected_key(name)
        if ekey not in expected:
            raise Stop("approved answer lacks %s at %s" % (ekey, where))
        exp = expected[ekey]
        if name not in actual:
            diffs.append("%s: MISSING OUTPUT (expected %s)" % (path, canon(exp)))
            continue
        act = actual[name]
        if name in SCALAR_FIELDS:
            if canon(exp) != canon(act):
                diffs.append("%s: expected %s, actual %s" % (path, canon(exp), canon(act)))
        elif name in ID_LIST_FIELDS:
            if not isinstance(act, list) or not all(isinstance(x, str) for x in act):
                diffs.append("%s: actual must be a list of strings: %s" % (path, canon(act)))
                continue
            _multiset_diff(path, [canon(x) for x in exp], [canon(x) for x in act], diffs)
        else:
            if not isinstance(act, list):
                diffs.append("%s: actual must be a list: %s" % (path, canon(act)))
                continue
            exp_items = []
            for item in exp:
                projected, problem = _project_record(name, item, path, True)
                if problem:
                    raise Stop("approved answer malformed: %s" % problem)
                exp_items.append(projected)
            act_items = []
            malformed = False
            for item in act:
                projected, problem = _project_record(name, item, path, False)
                if problem:
                    diffs.append(problem)
                    malformed = True
                else:
                    act_items.append(projected)
            if not malformed:
                _multiset_diff(path, exp_items, act_items, diffs)
    for name in PROCESS_FIELDS:
        path = "%s.%s" % (where, name)
        if name in expected:
            if name not in actual:
                diffs.append("%s: MISSING OUTPUT (expected %s)" % (path, canon(expected[name])))
            elif canon(expected[name]) != canon(actual[name]):
                diffs.append("%s: expected %s, actual %s" % (path, canon(expected[name]), canon(actual[name])))
        elif name in actual and not isinstance(actual[name], bool):
            diffs.append("%s: must be true or false: %s" % (path, canon(actual[name])))
    if expected_timestamps is not None and "timestamps" in actual:
        if canon(expected_timestamps) != canon(actual["timestamps"]):
            diffs.append(
                "%s.timestamps: expected %s, actual %s"
                % (where, canon(expected_timestamps), canon(actual["timestamps"]))
            )
    return diffs


def compare_case(case_id, expected, actual):
    if "subcases" not in expected:
        return compare_result(case_id, expected, actual, expected.get("timestamps"))
    if not isinstance(actual, dict):
        return ["%s: actual result is not an object" % case_id]
    diffs = []
    for key in sorted(set(actual) - set(["subcases"])):
        diffs.append("%s.%s: UNSUPPORTED EXTRA FIELD (subcase outcomes control)" % (case_id, key))
    subs = actual.get("subcases")
    if not isinstance(subs, list):
        diffs.append("%s.subcases: MISSING OUTPUT (list of subcase results)" % case_id)
        return diffs
    by_id = {}
    for sub in subs:
        sid = sub.get("id") if isinstance(sub, dict) else None
        if not isinstance(sid, str):
            diffs.append("%s.subcases: entry without a string id: %s" % (case_id, canon(sub)))
        elif sid in by_id:
            diffs.append("%s.subcases: DUPLICATE subcase %s" % (case_id, sid))
        else:
            by_id[sid] = sub
    expected_ids = []
    for esub in expected["subcases"]:
        sid = esub["id"]
        expected_ids.append(sid)
        if sid not in by_id:
            diffs.append("%s.subcases: MISSING subcase %s" % (case_id, sid))
            continue
        body = dict((k, v) for k, v in by_id[sid].items() if k != "id")
        diffs.extend(compare_result("%s[%s]" % (case_id, sid), esub, body, None))
    for sid in sorted(set(by_id) - set(expected_ids)):
        diffs.append("%s.subcases: UNEXPECTED subcase %s" % (case_id, sid))
    return diffs


def required_members():
    names = []
    for case_id in CASE_IDS:
        names.append("controlled/%s.json" % case_id)
        names.append("expected/%s.expected.json" % case_id)
    return names


def verify_evidence(files):
    if MANIFEST_NAME not in files:
        raise Stop("manifest.json not found")
    manifest_bytes = files[MANIFEST_NAME]
    if len(manifest_bytes) != MANIFEST_BYTES or sha256_hex(manifest_bytes) != MANIFEST_SHA256:
        raise Stop(
            "manifest identity mismatch: %d bytes, SHA-256 %s"
            % (len(manifest_bytes), sha256_hex(manifest_bytes))
        )
    manifest = parse_json(manifest_bytes)
    if manifest.get("contract_identity") != CONTRACT_ID or manifest.get("rubric_identity") != RUBRIC_ID:
        raise Stop("manifest contract or rubric identity mismatch")
    records = manifest.get("files")
    if not isinstance(records, list):
        raise Stop("manifest has no file list")
    declared = [r.get("filename") for r in records]
    if len(set(declared)) != len(declared):
        raise Stop("manifest declares a path more than once")
    required = set(required_members())
    if set(declared) != required:
        raise Stop(
            "manifest population mismatch: missing %s, unexpected %s"
            % (sorted(required - set(declared)), sorted(set(declared) - required))
        )
    present = set(files) - set([MANIFEST_NAME])
    if present != required:
        raise Stop(
            "evidence population mismatch: missing %s, undeclared %s"
            % (sorted(required - present), sorted(present - required))
        )
    for record in records:
        data = files[record["filename"]]
        if len(data) != record.get("bytes") or sha256_hex(data) != record.get("sha256"):
            raise Stop("evidence identity mismatch: %s" % record["filename"])
    answers = {}
    for case_id in CASE_IDS:
        fixture_bytes = files["controlled/%s.json" % case_id]
        fixture = parse_json(fixture_bytes)
        expected = parse_json(files["expected/%s.expected.json" % case_id])
        if fixture.get("fixture_id") != case_id or expected.get("fixture_id") != case_id:
            raise Stop("case identity mismatch: %s" % case_id)
        if expected.get("fixture_sha256") != sha256_hex(fixture_bytes):
            raise Stop("answer is not bound to its fixture: %s" % case_id)
        if fixture.get("contract_identity") != CONTRACT_ID:
            raise Stop("fixture contract identity mismatch: %s" % case_id)
        if expected.get("contract_identity") != CONTRACT_ID or expected.get("rubric_identity") != RUBRIC_ID:
            raise Stop("answer contract or rubric identity mismatch: %s" % case_id)
        _check_auxiliary(case_id, expected)
        answers[case_id] = expected
    return answers


def _check_auxiliary(case_id, expected):
    aux = expected.get("early_only_supported_values")
    if aux is None:
        return
    by_id = dict((v["observation_id"], v) for v in expected["expected_values"])
    for entry in aux:
        main = by_id.get(entry.get("observation_id"))
        if main is None:
            raise Stop("auxiliary early-only value has no matching expected value: %s" % case_id)
        for key, value in entry.items():
            main_key = "field" if key == "field_type" else key
            if main_key not in main or canon(main[main_key]) != canon(value):
                raise Stop("auxiliary early-only value disagrees with expected value: %s" % case_id)


def read_evidence_dir(root):
    files = {}
    manifest_path = os.path.join(root, MANIFEST_NAME)
    if not os.path.isfile(manifest_path):
        raise Stop("manifest.json not found in %s" % root)
    with open(manifest_path, "rb") as handle:
        files[MANIFEST_NAME] = handle.read()
    for sub in ("controlled", "expected"):
        folder = os.path.join(root, sub)
        if not os.path.isdir(folder):
            raise Stop("folder not found: %s" % folder)
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if not os.path.isfile(path):
                raise Stop("unexpected entry in evidence: %s/%s" % (sub, name))
            with open(path, "rb") as handle:
                files["%s/%s" % (sub, name)] = handle.read()
    return files


def verify_archive(path, files):
    with open(path, "rb") as handle:
        data = handle.read()
    if len(data) != ARCHIVE_BYTES or sha256_hex(data) != ARCHIVE_SHA256:
        raise Stop("archive identity mismatch: %d bytes, SHA-256 %s" % (len(data), sha256_hex(data)))
    with zipfile.ZipFile(path) as archive:
        names = [n for n in archive.namelist() if not n.endswith("/")]
        if len(names) != len(set(names)) or set(names) != set(files):
            raise Stop("archive members do not match the evidence folder")
        for name in names:
            if archive.read(name) != files[name]:
                raise Stop("archive member differs from the evidence folder: %s" % name)


def actual_population(names):
    wanted = dict(("%s.actual.json" % c, c) for c in CASE_IDS)
    problems = []
    for name in sorted(set(names) - set(wanted)):
        problems.append("UNEXPECTED ENTRY in actual results: %s" % name)
    return wanted, problems


def evaluate(answers, actual_bytes_by_name):
    wanted, problems = actual_population(list(actual_bytes_by_name))
    report = {}
    for name in sorted(wanted, key=lambda n: CASE_IDS.index(wanted[n])):
        case_id = wanted[name]
        if name not in actual_bytes_by_name:
            report[case_id] = ["%s: MISSING ACTUAL RESULT (%s)" % (case_id, name)]
            continue
        try:
            actual = parse_json(actual_bytes_by_name[name])
        except (ValueError, UnicodeDecodeError) as error:
            report[case_id] = ["%s: actual result is not valid strict JSON: %s" % (case_id, error)]
            continue
        report[case_id] = compare_case(case_id, answers[case_id], actual)
    return report, problems


def read_actual_dir(root):
    if not os.path.isdir(root):
        raise Stop("actual results folder not found: %s" % root)
    out = {}
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if os.path.isfile(path):
            with open(path, "rb") as handle:
                out[name] = handle.read()
        else:
            out[name] = b""
    return out


def reference_block(expected):
    block = dict((name, copy.deepcopy(expected[expected_key(name)])) for name in RESULT_FIELDS)
    for name in PROCESS_FIELDS:
        if name in expected:
            block[name] = expected[name]
    return block


def reference_actual(expected):
    if "subcases" in expected:
        subs = []
        for esub in expected["subcases"]:
            block = reference_block(esub)
            block["id"] = esub["id"]
            subs.append(block)
        return {"subcases": subs}
    return reference_block(expected)


def _find(case, name, key, value):
    for item in case[name]:
        if item.get(key) == value:
            return item
    raise KeyError(value)


def self_test(files):
    answers = verify_evidence(files)
    results = []

    def check(label, case_id, mutate, must_pass):
        actual = reference_actual(answers[case_id])
        mutate(actual)
        diffs = compare_case(case_id, answers[case_id], actual)
        ok = (not diffs) if must_pass else bool(diffs)
        results.append((ok, label, case_id, "accepted" if not diffs else "rejected"))

    def stop_check(label, mutate):
        changed = dict(files)
        mutate(changed)
        try:
            verify_evidence(changed)
            results.append((False, label, "evidence", "accepted"))
        except Stop:
            results.append((True, label, "evidence", "stopped"))

    for case_id in CASE_IDS:
        check("control: unmodified reference result", case_id, lambda a: None, True)

    def drop(name):
        return lambda a: a.pop(name)

    def setv(name, key, value, field, new):
        def run(a):
            _find(a, name, key, value)[field] = new
        return run

    def remove_item(name, key, value):
        def run(a):
            a[name].remove(_find(a, name, key, value))
        return run

    def add_item(name, item):
        return lambda a: a[name].append(item)

    def sub(index, inner):
        return lambda a: inner(a["subcases"][index])

    extra_value = {
        "observation_id": "o9",
        "player_id": "P9",
        "player_id_namespace": "TEST",
        "team": "TEST-A",
        "field": "designation",
        "literal_value": "Out",
        "normalized_value": "Out",
        "missing_state": None,
        "observed_for_date": None,
        "snapshot_id": "S1-2030-09-04T18:00:00Z",
        "evidence_locator": "o9",
    }
    null_flag = {"player_id": None, "player_id_namespace": None, "team": None, "reason": None}

    check("missing expected output: whole field absent", "F01", drop("governing"), False)
    check("missing expected output: one value absent", "F01", remove_item("values", "observation_id", "o2"), False)
    check("wrong normative value: literal", "F01", setv("values", "observation_id", "o1", "literal_value", "LP"), False)
    check("wrong normative value: canonical", "F01", setv("values", "observation_id", "o1", "normalized_value", "LP"), False)
    check("wrong normative value: trailing space in literal", "F02", lambda a: a["values"][0].update(literal_value=a["values"][0]["literal_value"] + " "), False)
    check("unexpected player", "F01", add_item("supported_players", "P9"), False)
    check("unexpected output: extra value record", "F01", add_item("values", extra_value), False)
    check("wrong missing state: BLANK reported as UNLISTED", "N03", sub(1, setv("values", "observation_id", "o1", "missing_state", "UNLISTED")), False)
    check("wrong missing state: UNKNOWN governing reported as null", "F06", setv("governing", "player_id", "P1", "missing_state", None), False)
    check("wrong missing state: empty text reported as null literal", "N03", sub(1, setv("values", "observation_id", "o1", "literal_value", None)), False)
    check("wrong governing reference", "F04", setv("governing", "player_id", "P1", "observation_id", "o1"), False)
    check("wrong governing capture time", "F16", setv("governing", "player_id", "P1", "captured_at", "2030-09-04T18:00:00Z"), False)
    check("governing chosen where conflict is unresolved", "F07", setv("governing", "player_id", "P1", "observation_id", "o1"), False)
    check("lost observation history", "F04", lambda a: a["observation_history"].remove("o1"), False)
    check("lost supersession reference", "F04", lambda a: a["superseded"].pop(), False)
    check("invented supersession", "N01", add_item("superseded", {"earlier": "o1", "later": "o2"}), False)
    check("missing required conflict", "F07", lambda a: a["conflicts"].pop(), False)
    check("conflict wrongly marked resolved", "F07", lambda a: a["conflicts"][0].update(resolved=True), False)
    check("post-cutoff evidence admitted as eligible", "F12", add_item("eligible_evidence", "o2"), False)
    check("exclusion dropped", "F12", lambda a: a["excluded_evidence"].pop(), False)
    check("wrong exclusion reason", "F13", lambda a: a["excluded_evidence"][0].update(reason="OUT_OF_SCOPE"), False)
    check("wrong safe disposition", "F13", lambda a: a.update(safe_disposition="SUCCESSFUL_EMPTY"), False)
    check("invalid cutoff but players evaluated", "N07", lambda a: a.update(player_evaluation_performed=True), False)
    check("invalid cutoff process field absent", "N07", drop("eligibility_evaluation_performed"), False)
    check("missing normative flag", "F06", lambda a: a["flags"].pop(), False)
    check("flag with wrong attribution", "F06", lambda a: a["flags"][0].update(player_id="P2"), False)
    check("unexpected flag", "F01", add_item("flags", dict(null_flag, code="POTENTIAL_STALENESS")), False)
    check("human review requirement wrong", "F07", lambda a: a.update(human_review_required=False), False)
    check("review reason missing", "N01", lambda a: a["review_reasons"].remove("UNRESOLVED_CHRONOLOGY"), False)
    check("unsupported extra fact: unknown top-level field", "F01", lambda a: a.update(injury_severity="high"), False)
    check("unsupported extra fact: unknown field inside a value", "F01", lambda a: a["values"][0].update(probability=0.5), False)
    check("duplicate record changes multiplicity", "F01", lambda a: a["values"].append(copy.deepcopy(a["values"][0])), False)
    check("type confusion: false reported as 0", "F01", lambda a: a.update(human_review_required=0), False)
    check("subcase missing", "N03", lambda a: a["subcases"].pop(), False)
    check("subcase added", "N03", lambda a: a["subcases"].append(dict(copy.deepcopy(a["subcases"][2]), id="N03-D")), False)
    check("aggregate field supplied where subcases control", "N03", lambda a: a.update(safe_disposition="SUPPORTED"), False)
    check("unreadable source reported as successful empty", "N03", sub(0, lambda s: s.update(safe_disposition="SUCCESSFUL_EMPTY")), False)
    check("timestamps supplied but wrong", "F01", lambda a: a.update(timestamps={"cutoff": "2030-09-09T18:00:00Z"}), False)

    check("control: explanatory flag reason text differs", "F06", lambda a: a["flags"][0].update(reason="different wording"), True)
    check("control: flag reason omitted", "F06", lambda a: a["flags"][0].pop("reason"), True)
    check("control: list order differs", "F01", lambda a: (a["values"].reverse(), a["observation_history"].reverse(), a["governing"].reverse()), True)
    check("control: conflict observation order differs", "F07", lambda a: a["conflicts"][0]["observations"].reverse(), True)
    check("control: correct timestamps supplied", "F01", lambda a: a.update(timestamps=copy.deepcopy(answers["F01"]["timestamps"])), True)

    def flip(name):
        def run(changed):
            data = bytearray(changed[name])
            data[-2] ^= 1
            changed[name] = bytes(data)
        return run

    stop_check("evidence: approved answer altered by one bit", flip("expected/F12.expected.json"))
    stop_check("evidence: controlled fixture altered by one bit", flip("controlled/F01.json"))
    stop_check("evidence: manifest altered by one bit", flip(MANIFEST_NAME))
    stop_check("evidence: required case missing", lambda c: c.pop("expected/N07.expected.json"))
    stop_check("evidence: undeclared extra case", lambda c: c.update({"expected/F17.expected.json": b"{}"}))
    stop_check("evidence: line endings converted", lambda c: c.update({"controlled/F01.json": c["controlled/F01.json"].replace(b"\n", b"\r\n")}))

    perfect = dict(("%s.actual.json" % c, canon(reference_actual(answers[c])).encode("utf-8")) for c in CASE_IDS)

    def population_check(label, mutate, must_accept):
        changed = dict(perfect)
        mutate(changed)
        report, problems = evaluate(answers, changed)
        accepted = not problems and all(not d for d in report.values())
        results.append((accepted == must_accept, label, "population", "accepted" if accepted else "rejected"))

    population_check("control: complete reference population", lambda c: None, True)
    population_check("population: one actual result missing", lambda c: c.pop("F09.actual.json"), False)
    population_check("population: unexpected extra actual result", lambda c: c.update({"F17.actual.json": b"{}"}), False)
    population_check("population: actual result is not JSON", lambda c: c.update({"F02.actual.json": b"{"}), False)
    population_check("population: duplicate key in actual result", lambda c: c.update({"F02.actual.json": c["F02.actual.json"][:-1] + b',"flags":[]}'}), False)
    population_check("population: one case substituted with another", lambda c: c.update({"F04.actual.json": c["F05.actual.json"], "F01.actual.json": c["F02.actual.json"]}), False)

    failed = 0
    for ok, label, target, outcome in results:
        if not ok:
            failed += 1
        print("%s  %-10s %s [%s]" % ("OK  " if ok else "MISS", target, label, outcome))
    print("SELF-TEST CHECKS: %d" % len(results))
    print("SELF-TEST MISSES: %d" % failed)
    print("SELF-TEST RESULT: %s" % ("PASS" if failed == 0 else "FAIL"))
    return failed == 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=COMPARATOR_ID)
    parser.add_argument("--evidence", required=True, help="folder holding manifest.json, controlled/ and expected/")
    parser.add_argument("--actual", help="folder holding one <CASE>.actual.json per required case")
    parser.add_argument("--archive", help="optional original R2 archive to authenticate against the folder")
    parser.add_argument("--self-test", action="store_true", help="prove the comparator rejects wrong results")
    args = parser.parse_args(argv)
    print("COMPARATOR: %s" % COMPARATOR_ID)
    try:
        if bool(args.actual) == bool(args.self_test):
            raise Stop("give exactly one of --actual or --self-test")
        files = read_evidence_dir(args.evidence)
        answers = verify_evidence(files)
        print("EVIDENCE IDENTITY: PASS (manifest SHA-256 %s; 46 members; 23 case pairs)" % MANIFEST_SHA256)
        if args.archive:
            verify_archive(args.archive, files)
            print("ARCHIVE IDENTITY: PASS (SHA-256 %s)" % ARCHIVE_SHA256)
        if args.self_test:
            return EXIT_ACCEPTED if self_test(files) else EXIT_SELF_TEST_FAILED
        report, problems = evaluate(answers, read_actual_dir(args.actual))
    except Stop as error:
        print("STOP: %s" % error)
        return EXIT_STOP
    passed = 0
    for case_id in CASE_IDS:
        diffs = report[case_id]
        if diffs:
            print("%s: FAIL" % case_id)
            for line in diffs:
                print("  " + line)
        else:
            passed += 1
            print("%s: PASS" % case_id)
    for line in problems:
        print(line)
    print("REQUIRED CASES: %d" % len(CASE_IDS))
    print("CASES PASSING: %d" % passed)
    if passed == len(CASE_IDS) and not problems:
        print("RESULT: ACCEPTED - STRICT PASS 23 OF 23")
        return EXIT_ACCEPTED
    print("RESULT: NOT ACCEPTED")
    return EXIT_NOT_ACCEPTED


if __name__ == "__main__":
    sys.exit(main())
