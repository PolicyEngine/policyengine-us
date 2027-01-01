import numpy as np
import pytest
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation
from policyengine_core.variables import Variable

from policyengine_us.entities import SPMUnit
from policyengine_us.model_api import MONTH, YEAR, USD
from policyengine_us.system import system


class spm_unit_fpg(Variable):
    value_type = float
    entity = SPMUnit
    label = "Flat monthly guideline"
    definition_period = MONTH
    unit = USD

    def formula(spm_unit, period, parameters):
        return 3_100


class hhs_smi(Variable):
    value_type = float
    entity = SPMUnit
    label = "Reformed annual median"
    definition_period = YEAR
    unit = USD

    def formula(spm_unit, period, parameters):
        return 40_000


def family_situation():
    situation = {
        key: {}
        for key in ("people", "tax_units", "marital_units", "spm_units", "households")
    }
    for i in range(2):
        parent, child, relative = (
            f"{name}{i}" for name in ("parent", "child", "relative")
        )
        people = situation["people"]
        people[parent] = {
            "age": {2026: 30},
            "person_id": {2026: 1},
            "employment_income": {2026: 36_000},
            "weekly_hours_worked_before_lsr": {2026: 40},
        }
        people[child] = {
            "age": {2026: 1},
            "person_id": {2026: 2},
            "is_tax_unit_dependent": {2026: True},
            "parent_1_id": {2026: 1},
            "childcare_hours_per_day": {2026: 8},
            "childcare_hours_per_week": {2026: 40},
            "ms_ccpp_provider_type": {2026: "CENTER"},
        }
        members = [parent, child]
        situation["tax_units"][parent] = {"members": members.copy()}
        if i:
            members.append(relative)
            people[relative] = {
                "age": {2026: 54},
                "person_id": {2026: 3},
                "ms_ccpp_family_role": {2026: "OUTSIDE"},
                "is_full_time_student": {2026: True},
            }
            people[parent]["parent_1_id"] = {2026: 3}
            situation["tax_units"][relative] = {"members": [relative]}
        for name in members:
            situation["marital_units"][name] = {"members": [name]}
        situation["spm_units"][parent] = {
            "members": members,
            "snap": {2026: 1_200},
            "spm_unit_pre_subsidy_childcare_expenses": {2026: 4_200},
        }
        situation["households"][parent] = {
            "members": members,
            "state_code": {2026: "MS"},
            "household_market_income": {2026: 36_000},
        }
    return situation


@pytest.mark.parametrize(
    "change,expected",
    [
        # $3,000 monthly income is exempt. $36,000 exceeds 85% of $40,000.
        (spm_unit_fpg, 4_200),
        (hhs_smi, 0),
        # Nine fees of $201.50 and three of $200.42 on the $37,000 chart row.
        ("snap", 1_785.24),
        # Counting the wages twice exceeds both income ceilings.
        ("household_market_income", 0),
    ],
)
def test_family_income_reforms(change, expected):
    if isinstance(change, str):
        sources = system.parameters(
            "2026-01"
        ).gov.states.ms.dhs.ccpp.income.countable_income.unearned_sources
        reform = Reform.from_dict(
            {
                "gov.states.ms.dhs.ccpp.income.countable_income.unearned_sources": {
                    "2026-01-01.2026-12-31": [*sources, change]
                }
            },
            country_id="us",
        )
    else:

        class reform(Reform):
            def apply(self):
                self.replace_variable(change)

    sim = Simulation(tax_benefit_system=reform(system), situation=family_situation())
    total = np.zeros(2)
    for month in range(1, 13):
        total += sim.calculate("ms_ccpp", f"2026-{month:02}")
    assert np.rint(total * 100).tolist() == [round(expected * 100)] * 2
