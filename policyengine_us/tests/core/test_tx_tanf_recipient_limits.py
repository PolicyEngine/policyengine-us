"""Texas TANF recipients at the income limit, to a tenth of a cent a year.

1 TAC 372.408(a)(2) passes income "equal to or less than" the recognizable needs
amount. For every group size and caretaker type in the published chart, and one
size above it, this enters ordinary yearly amounts that put a family exactly at the
limit, one cent of yearly wages or interest above it, and one cent below it. The
expected results come from whole-number arithmetic, not from the model.
"""

import random

import numpy as np

from policyengine_us import Simulation

MONTH = "2026-10"
YEAR = "2026"
# Texas Works Handbook C-111, effective October 1, 2026: (recognizable needs, maximum
# grant) by size. The last pair adds $43 and $89 for a sixteenth person.
CHART = {
    # No certified parent: here, a parent on SSI, whose own income is excluded.
    0: dict(
        enumerate(
            [(64, 132), (92, 191), (130, 267), (154, 319), (198, 409), (214, 442)]
            + [(267, 551), (293, 605), (337, 694), (363, 748), (406, 837)]
            + [(432, 890), (475, 979), (501, 1033), (544, 1121), (587, 1210)],
            start=1,
        )
    ),
    # One parent. Size one is the parent of a child on SSI.
    1: dict(
        enumerate(
            [(78, 162), (163, 336), (188, 388), (226, 466), (251, 517), (288, 595)]
            + [(313, 646), (356, 735), (382, 788), (425, 877), (451, 930)]
            + [(494, 1019), (520, 1073), (563, 1162), (589, 1215), (632, 1304)],
            start=1,
        )
    ),
    # Two parents. Size two is the parents of a child on SSI.
    2: dict(
        enumerate(
            [(125, 257), (206, 425), (231, 477), (268, 553), (294, 606), (330, 680)]
            + [(356, 733), (399, 822), (425, 875), (468, 964), (494, 1018)]
            + [(537, 1107), (563, 1160), (606, 1249), (649, 1338)],
            start=2,
        )
    ),
}
WORK_EXPENSE = 120 * 12 * 100  # cents a year
LARGEST_DEDUCTION = 1_400 * 12 * 100


def countable_wages(cents):
    """What counts of a worker's yearly wages, in tenths of a cent."""
    rest = max(cents - WORK_EXPENSE, 0)
    # The deduction is 90% of the rest, up to $1,400 a month.
    return rest * 10 - min(rest * 9, LARGEST_DEDUCTION * 10)


def family_at_limit(draw, parents, limit):
    """Yearly cents that put a family of `parents` parents exactly at `limit`."""
    to_fill = limit * 12 * 1000
    wages = [0, 0]
    care = 0
    if parents:
        # A whole number of ten cents above the work expense leaves whole cents.
        most = min(to_fill // 20, LARGEST_DEDUCTION // 9 * 10)
        wages[0] = WORK_EXPENSE + draw.randrange(1, most // 10) * 10
        to_fill -= countable_wages(wages[0])
    if parents == 2 and limit >= 325:
        # The second worker is past the $1,400 cap, so each cent counts in full.
        counted = draw.randrange(190_000, to_fill // 10 - 5_000)
        wages[1] = WORK_EXPENSE + LARGEST_DEDUCTION + counted
        to_fill -= countable_wages(wages[1])
    if parents and draw.random() < 0.5:
        # At most $100 a month, below the $175 for one child.
        earned = sum(countable_wages(w) for w in wages)
        care = draw.randrange(1, min(120_000, earned // 10))
        to_fill += care * 10
    # Split the rest between interest and rent.
    assert to_fill % 10 == 0 and to_fill >= 20
    interest = draw.randrange(1, to_fill // 10)
    return wages, care, [interest, to_fill // 10 - interest]


def families():
    draw = random.Random(11337)
    for parents, chart in CHART.items():
        for size, (limit, grant) in chart.items():
            for _ in range(4):
                wages, care, unearned = family_at_limit(draw, parents, limit)
                changes = [(0, 0), (0, 1), (0, -1)]
                if parents:
                    changes += [(1, 0), (-1, 0)]
                for more_wages, more_interest in changes:
                    new_wages = [wages[0] + more_wages, wages[1]]
                    new_unearned = [unearned[0] + more_interest, unearned[1]]
                    earned = sum(countable_wages(w) for w in new_wages)
                    income = max(earned - care * 10, 0) + sum(new_unearned) * 10
                    passes = income <= limit * 12 * 1000
                    assert passes == (more_wages + more_interest <= 0)
                    # A-1341.1 rounds income down to the dollar. The least is $10.
                    paid = max(grant - income // 12_000, 10) if passes else 0
                    yield parents, size, new_wages, care, new_unearned, passes, paid


def situation(cases):
    people, tax_units, spm_units, households = {}, {}, {}, {}
    for i, (parents, size, wages, care, unearned, _, _) in enumerate(cases):
        adults = {}
        for j in range(max(parents, 1)):
            adults[f"p{i}_{j}"] = {
                "age": {YEAR: 35 + j},
                "is_tax_unit_head_or_spouse": {YEAR: True},
                "employment_income": {YEAR: wages[j] / 100},
                "receives_ssi": {MONTH: parents == 0},
                "person_id": {YEAR: j + 1},
            }
        # A child on SSI when the parents fill the whole certified group.
        certified_children = size - parents
        children = {
            f"c{i}_{j}": {
                "age": {YEAR: 3 + j % 10},
                "is_tax_unit_dependent": {YEAR: True},
                "receives_ssi": {MONTH: certified_children == 0},
                "person_id": {YEAR: 11 + j},
                "parent_1_id": {YEAR: 1},
                "parent_2_id": {YEAR: 2 if parents == 2 else 0},
            }
            for j in range(max(certified_children, 1))
        }
        holder = next(iter(adults if parents else children))
        members = {**adults, **children}
        members[holder]["interest_income"] = {YEAR: unearned[0] / 100}
        members[holder]["rental_income"] = {YEAR: unearned[1] / 100}
        people |= members
        tax_units[f"t{i}"] = {"members": list(members)}
        spm_units[f"s{i}"] = {
            "members": list(members),
            "is_tanf_enrolled": {MONTH: True},
            "childcare_expenses": {YEAR: care / 100},
        }
        households[f"h{i}"] = {"members": list(members), "state_code": {YEAR: "TX"}}
    return {
        "people": people,
        "tax_units": tax_units,
        "spm_units": spm_units,
        "households": households,
    }


def test_recipients_at_and_around_every_limit():
    cases = list(families())
    sim = Simulation(situation=situation(cases))
    size = sim.calculate("tx_tanf_assistance_unit_size", MONTH)
    np.testing.assert_array_equal(size, [case[1] for case in cases])
    passes = sim.calculate("tx_tanf_recognizable_needs_test", MONTH)
    wrong = np.flatnonzero(np.asarray(passes) != [case[5] for case in cases])
    assert len(wrong) == 0, [cases[i] for i in wrong[:5]]
    grant = sim.calculate("tx_regular_tanf", MONTH)
    np.testing.assert_array_equal(grant, [case[6] for case in cases])
