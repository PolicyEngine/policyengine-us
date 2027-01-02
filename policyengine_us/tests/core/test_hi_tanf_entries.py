"""Exercise raw situation entries that the YAML runner normalizes."""

import pytest

from policyengine_us import Simulation


def grants(*homes):
    situation = {"people": {}}
    for index, home in enumerate(homes):
        members = []
        for position, person in enumerate(home):
            name = f"person_{index}_{position}"
            situation["people"][name] = person
            members.append(name)
        for group in ("families", "spm_units", "tax_units", "households"):
            unit = {"members": members}
            if group == "households":
                unit["state_code"] = "HI"
            situation.setdefault(group, {})[f"home_{index}"] = unit
    return Simulation(situation=situation).calculate("hi_tanf", 2026).tolist()


@pytest.mark.parametrize("year", [None, "2026", 2026])
@pytest.mark.parametrize(
    "name, value, expected",
    [
        # Monthly standard $627, less $617 unearned or
        # ($1,500 - $300 - $200) x 45% = $450 earned.
        ("is_parent", True, 7_524),
        ("tanf_gross_unearned_income", 7_404, 120),
        ("tanf_gross_earned_income", 18_000, 2_124),
    ],
)
def test_parent_entries(year, name, value, expected):
    entry = value if year is None else {year: value}
    assert grants([{"age": 40, name: entry}, {"age": 8}]) == [expected]


@pytest.mark.parametrize("entry", [None, {"2026": None}])
def test_missing_parent_entry(entry):
    assert grants([{"age": 40, "is_parent": entry}, {"age": 8}]) == [7_524]


def test_siblings_without_parent():
    assert grants([{"age": age, "is_parent": False} for age in (17, 4)]) == [0]


@pytest.mark.parametrize("reverse", [False, True])
def test_income_total_only_overrides_own_sources(reverse):
    # Separate sources round down to $617 and $0 per month.
    homes = [
        [{"age": 40, "tanf_gross_unearned_income": 7_404}, {"age": 8}],
        [{"age": 32, "pension_income": 7_413, "interest_income": 3}, {"age": 5}],
    ]
    if reverse:
        homes.reverse()
    assert grants(*homes) == [120, 120]


def test_parent_answer_only_applies_to_own_home():
    siblings = [{"age": age, "is_parent": {2026: False}} for age in (17, 4)]
    unspecified = [{"age": 17}, {"age": 4}]
    assert grants(siblings) == [0]
    assert grants(unspecified) == [9_408]
    assert grants(siblings, unspecified) == [0, 9_408]


@pytest.mark.parametrize("reverse", [False, True])
def test_partial_size_and_work_entries(reverse):
    # Core fills missing array entries with zero. Neither the size nor the
    # work answer entered for one household describes the other households.
    homes = [
        ({}, {}, 7_524),
        ({}, {"spm_unit_size": 2}, 7_524),
        ({"hi_tanf_work_eligible_person": False}, {}, 9_408),
        ({"hi_tanf_work_exempt": True}, {}, 9_408),
    ]
    if reverse:
        homes.reverse()
    situation = {"people": {}, "spm_units": {}, "households": {}}
    for i, (parent, unit, _) in enumerate(homes):
        adult, child = f"adult{i}", f"child{i}"
        situation["people"][adult] = {"age": 35, **parent}
        situation["people"][child] = {"age": 8}
        members = [adult, child]
        situation["spm_units"][adult] = {"members": members, **unit}
        situation["households"][adult] = {"members": members, "state_code": "HI"}
    simulation = Simulation(situation=situation)
    assert simulation.calculate("hi_tanf", 2026).tolist() == [
        amount for _, _, amount in homes
    ]


def test_missing_full_time_answer_beside_explicit_answers():
    def home(**school):
        return [{"age": 35}, {"age": 18, **school}]

    assert grants(
        home(is_in_k12_school=True),
        home(is_in_secondary_school=True, is_full_time_student=False),
        home(is_full_time_college_student=True, is_full_time_student=True),
        home(is_in_k12_school=True, hi_tanf_part_time_secondary_student=True),
    ) == [7_524, 0, 0, 0]


def test_two_person_grant_without_other_entries():
    assert grants([{"age": 35}, {"age": 8}]) == [7_524]


def household_simulation(*homes, year=2026):
    situation = {"people": {}}
    for index, (people, payments) in enumerate(homes):
        names = [f"p{index}_{i}" for i in range(len(people))]
        people = [
            {k: v if isinstance(v, dict) else {year: v} for k, v in p.items()}
            for p in people
        ]
        situation["people"].update(zip(names, people))
        key = f"home_{index}"
        for group in ("families", "tax_units", "spm_units", "households"):
            situation.setdefault(group, {})[key] = {"members": names}
        situation["households"][key]["state_code"] = {year: "HI"}
        situation["spm_units"][key].update(payments)
        adults = [
            name for name, person in zip(names, people) if person["age"][year] >= 18
        ]
        for members in [adults] + [[name] for name in names if name not in adults]:
            situation.setdefault("marital_units", {})[members[0]] = {"members": members}
    return Simulation(situation=situation)


def single_parent(**entries):
    return [{"age": 35, **entries}, {"age": 8}]


def worker_home(**entries):
    return [
        {"age": 35, "employment_income": 18_000, "weekly_hours_worked_before_lsr": 32},
        {
            "age": 34,
            "is_disabled": True,
            "takes_up_ssi_if_eligible": False,
            "pre_subsidy_care_expenses": 2_100,
            **entries,
        },
        {"age": 8},
    ]


def support_home(**entries):
    return [
        {
            "age": 35,
            "employment_income": {2024: 7_596},
            "child_support_received": {2024: 1_524},
            **entries,
        },
        {"age": 34, "employment_income": {2024: 7_416}},
        {"age": 8},
        {"age": 6},
        {"age": 4},
    ]


def check_entries(cases, period, variable="hi_tanf"):
    # A missing row, a stored zero and a dated input are distinct in raw Core
    # situations. Check each home alone and in both population orders.
    year = int(str(period)[:4])
    for rows in (cases, cases[::-1], *([case] for case in cases)):
        homes, expected = zip(*rows)
        simulation = household_simulation(*homes, year=year)
        assert simulation.calculate(variable, period).tolist() == list(expected)


def test_itemized_and_undivided_totals():
    parts = dict(pension_income=7_413, interest_income=3)
    # $617 + $0 leaves $10. Undivided $618 and conflicting $619
    # leave $9 and $8 withheld under HAR 17-680-7(e).
    check_entries(
        [
            ((single_parent(**parts, tanf_gross_unearned_income=7_416), {}), 120),
            ((single_parent(tanf_gross_unearned_income=7_416), {}), 0),
            ((single_parent(**parts, tanf_gross_unearned_income=7_428), {}), 0),
            ((single_parent(**parts, tanf_gross_unearned_income=0), {}), 7_524),
        ],
        2026,
    )


def test_monthly_total_at_minimum():
    check_entries(
        [
            (
                (single_parent(tanf_gross_unearned_income={"2026-01": amount}), {}),
                expected,
            )
            for amount, expected in [(617.99, 10), (618, 0), (618.01, 0)]
        ],
        "2026-01",
    )


def test_withheld_payment_entries():
    # A January override still leaves eleven months with $9 withheld.
    check_entries(
        [
            ((single_parent(pension_income=7_416), payments), expected)
            for payments, expected in [
                ({}, True),
                ({"hi_tanf": {"2026-01": 0}}, True),
                ({"tanf": {2026: 0}}, False),
                ({"tanf_if_takes_up": {2026: 0}}, False),
                ({"hi_tanf": {2026: 0}}, False),
            ]
        ],
        2026,
        "is_tanf_recipient_paid_or_withheld",
    )


def test_dated_ssi_beside_annual_zero():
    # $582 in January plus eleven months at $627.
    check_entries(
        [
            ((single_parent(ssi={"2026-01": 100}), {}), 7_479),
            ((single_parent(ssi={2026: 0}), {}), 7_524),
        ],
        2026,
    )


def test_care_fallback_beside_explicit_zero():
    # $788 - ($1,500 - $300 - $200 - $550), plus $175 with care.
    check_entries(
        [
            ((worker_home(), {}), 6_156),
            ((worker_home(care_expenses=0), {}), 4_056),
        ],
        2026,
    )


def test_transfers_beside_retained_support():
    # $860 - $139 - $133 = $588, or $461 when the family keeps $127.
    enrolled = {"is_tanf_enrolled": {2024: True}}
    later = {f"2024-{month:02}": 127 for month in range(2, 13)}
    check_entries(
        [
            ((support_home(**entries), enrolled), expected)
            for entries, expected in [
                ({}, 5_532),
                ({"hi_tanf_child_support_transferred": {2024: 0}}, 5_532),
                ({"hi_tanf_child_support_transferred": {2024: 1_524}}, 7_056),
                (
                    {
                        "hi_tanf_child_support_transferred": later,
                        "tanf_gross_unearned_income": {2024: 1_524},
                    },
                    6_929,
                ),
            ]
        ],
        2024,
    )


def test_transfer_default_and_cap():
    simulation = household_simulation(
        (support_home(hi_tanf_child_support_transferred={"2024-01": 150}), {}),
        (support_home(hi_tanf_child_support_transferred={"2024-01": -1}), {}),
        (
            support_home(
                hi_tanf_child_support_transferred={"2024-01": 127},
                tanf_gross_unearned_income={2024: 1_536},
            ),
            {},
        ),
        year=2024,
    )
    assert (
        simulation.calculate("hi_tanf_child_support_transferred", "2024-02").tolist()
        == [0] * 15
    )
    # The unrelated $128 total remains authoritative.
    assert simulation.calculate(
        "hi_tanf_gross_unearned_income_person", "2024-01"
    ).tolist()[::5] == [0, 127, 128]


def test_source_list_start_and_matching_earned_total():
    # Before the lists begin only the total is available. From July the
    # two intact sources each lose their monthly fraction (HAR 17-676-50).
    simulation = household_simulation(
        (
            single_parent(
                pension_income=7_413,
                interest_income=3,
                tanf_gross_unearned_income=7_416,
                employment_income_before_lsr=7_413,
                self_employment_income_before_lsr=3,
                tanf_gross_earned_income=7_416,
            ),
            {},
        ),
        year=2010,
    )
    for kind in ("earned", "unearned"):
        name = f"hi_tanf_gross_{kind}_income_person"
        assert simulation.calculate(name, "2010-06").tolist() == [618, 0]
        assert simulation.calculate(name, "2010-07").tolist() == [617, 0]
