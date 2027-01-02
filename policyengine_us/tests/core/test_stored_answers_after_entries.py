"""Stored answers follow an entry that is made after they were calculated."""

import numpy as np

from policyengine_us import Simulation


def one_home(people, state, year, **groups):
    members = list(people)
    return Simulation(
        situation={
            "people": people,
            **groups,
            "households": {"home": {"members": members, "state_code": {year: state}}},
        }
    )


def test_entered_earnings_on_a_branch_replace_a_business_loss():
    refugee = {
        "immigration_status": {2024: "REFUGEE"},
        "years_since_us_entry": {2024: 0},
    }
    people = {
        "with_loss": {
            **refugee,
            "age": {2024: 45},
            "employment_income_before_lsr": {2024: 13_656},
            "self_employment_income_before_lsr": {2024: -7_920},
            "child_support_expense": {2024: 12},
            "tanf_gross_unearned_income": {"2024-07": 0},
        },
        "spouse": {
            **refugee,
            "age": {2024: 44},
            "is_disabled": {2024: True},
            "receives_ssi": {"2024-07": True},
            "ssi": {"2024-07": 943},
            "tanf_gross_unearned_income": {"2024-07": 0},
        },
    }
    couple = {"couple": {"members": list(people)}}
    simulation = one_home(people, "WA", 2024, marital_units=couple, spm_units=couple)
    simulation.calculate("wa_tanf_countable_resources", "2024-07")

    branch = simulation.get_branch("entered_earnings")
    branch.set_input("tanf_gross_earned_income", "2024-07", np.array([478, 0]))
    # An entered total shows no loss: the standard for one.
    assert branch.calculate("wa_tanf_payment_standard", "2024-07").tolist() == [450]
    # Without it, the loss keeps the spouse on SSI in the unit: the standard for two.
    assert simulation.calculate("wa_tanf_payment_standard", "2024-07").tolist() == [570]


def test_corrected_earnings_change_both_income_tests_of_californias_program():
    worker = {
        "worker": {
            "age": {2026: 45},
            "is_disabled": {2026: True},
            "employment_income": {2026: 50_000},
        }
    }
    simulation = one_home(worker, "CA", 2026)
    assert simulation.calculate("ca_wdp_income_eligible", 2026).all()

    simulation = one_home(worker, "CA", 2026)
    simulation.calculate("ca_wdp_ssi_ssp_income_eligible", 2026)
    simulation.set_input("ca_wdp_gross_earned_income", 2026, np.array([100_000]))
    assert not simulation.calculate("ca_wdp_income_eligible", 2026).any()


def test_correction_of_one_month_changes_north_dakotas_answer_for_the_year():
    people = {
        "mother": {
            "age": {2026: 40},
            "person_id": {2026: 1},
            "is_tax_unit_head": {2026: True},
            "employment_income_before_lsr": {2026: 24_000},
        },
        "daughter": {
            "age": {2026: 18},
            "person_id": {2026: 2},
            "parent_1_id": {2026: 1},
            "parent_2_id": {2026: 99},
            "is_tax_unit_head": {2026: True},
        },
        "baby": {
            "age": {2026: 0},
            "person_id": {2026: 3},
            "parent_1_id": {2026: 2},
            "parent_2_id": {2026: 98},
            "is_tax_unit_head": {2026: False},
        },
    }
    # Once the model has calculated SSI, it drops most results after an entry anyway.
    no_ssi = {f"2026-{month:02d}": 0 for month in range(1, 13)}
    people = {name: {**person, "ssi": no_ssi} for name, person in people.items()}
    simulation = one_home(
        people,
        "ND",
        2026,
        spm_units={"home": {"members": list(people)}},
        tax_units={
            "mother": {"members": ["mother"]},
            "daughter": {"members": ["daughter", "baby"]},
        },
    )
    assert simulation.calculate("nd_tanf_budgets_stepfamily", "2026-04").all()
    simulation.set_input("nd_tanf_unsettled_child_support", "2026-01", np.array([100]))
    assert not simulation.calculate("nd_tanf_budgets_stepfamily", "2026-05").any()
