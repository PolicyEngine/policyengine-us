"""Check Form 7206 against exact fractions in one batch of single filers."""

from fractions import Fraction
from math import nextafter
from random import Random

import numpy as np

from policyengine_us import Simulation


KINDS = ("SCHEDULE_C", "SCHEDULE_F", "PARTNERSHIP", "S_CORPORATION")
INCOMES = (
    "self_employment_income",
    "farm_operations_income",
    "partnership_self_employment_net_earnings",
    "s_corp_shareholder_medicare_wages",
)


def reference(incomes, health, pension, share, tax, deduction):
    # Allocate Schedule 1 line 15 by profit. Wages enter line 11 directly.
    total = sum(incomes[:3])
    earnings = [profit * (1 - tax / (total or 1)) for profit in incomes[:3]]
    limits = [share * incomes[3]]
    for i, amount in enumerate(earnings):
        # Split each kind into the business with the plan and its peers.
        # Group the peers' employer contributions by employer, then add
        # 2025 elective deferrals, subject to the peers' combined earnings.
        covered = [
            value if pension in ("ALL", KINDS[j]) else Fraction(0)
            for j, value in enumerate(earnings)
        ]
        peers = covered.copy()
        peers[i] *= 1 - share
        own = min(sum(peers[:2]), sum(covered[:2]) / 5)
        capacity = min(sum(peers), own + peers[2] / 5 + 23_500)
        charge = max(0, deduction - capacity) if pension in ("ALL", KINDS[i]) else 0
        limits.insert(i, max(0, amount * share - charge))
    return max(limits) if health == "UNSPECIFIED" else limits[KINDS.index(health)]


def test_random_business_shares():
    rng = Random(10528)
    people = {}
    cases = []
    for i in range(96):
        active = rng.sample(range(4), 1 + i % 4)
        incomes = [rng.randint(1, 32_000) if j in active else 0 for j in range(4)]
        pension = rng.choice(("ALL", "ALL", *KINDS[:3]))
        health = rng.choice(("UNSPECIFIED", KINDS[rng.choice(active)]))
        facts = dict(zip(INCOMES, incomes))
        facts.update(
            age=40,
            employment_income=incomes[3],
            self_employed_pension_plan_business=pension,
            self_employed_pension_contributions_desired=(
                rng.randint(1, 45_000) if i % 3 else 0
            ),
            self_employed_health_insurance_plan_business=health,
        )
        shares = (None, 1, 0, nextafter(0, 1), nextafter(1, 0), rng.random())
        for share in shares:
            name = f"person{len(people)}"
            people[name] = {key: {2025: value} for key, value in facts.items()}
            if share is not None:
                people[name]["self_employed_health_insurance_plan_business_share"] = {
                    2025: share
                }
            cases.append(
                (incomes, health, pension, Fraction(1 if share is None else share))
            )

    groups = {name: {"members": [name]} for name in people}
    sim = Simulation(
        situation={"people": people, "tax_units": groups, "households": groups}
    )
    actual = sim.calculate("self_employed_health_insurance_earned_income_limit", 2025)
    taxes = sim.calculate("self_employment_tax_ald_person", 2025)
    deductions = sim.calculate("self_employed_pension_contribution_ald_person", 2025)
    rows = actual.reshape(-1, len(shares))
    assert rows[:, 0].tobytes() == rows[:, 1].tobytes()
    assert np.all(rows <= rows[:, :1])
    expected = [
        float(reference(*case, Fraction(float(tax)), Fraction(float(deduction))))
        for case, tax, deduction in zip(cases, taxes, deductions)
    ]
    np.testing.assert_allclose(actual, expected, rtol=0, atol=0.01)
