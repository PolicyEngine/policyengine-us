from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_living_arrangement import (
    NEAABDLivingArrangement,
)


class ne_aabd_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Nebraska AABD countable income for applicants without SSI"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=40"

    def formula_2022_06_06(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.aabd.income_disregard
        year = period.this_year
        annual_earned = add(
            person,
            year,
            ["employment_income", "total_self_employment_income", "farm_income"],
        )
        annual_unearned = person("ssi_unearned_income", year)
        # Keep annual cents before converting to monthly dollars so float32
        # sums and division do not create a positive grant at the cutoff.
        earned = np.round(annual_earned.astype(float), 2) / MONTHS_IN_YEAR
        unearned = np.round(annual_unearned.astype(float), 2) / MONTHS_IN_YEAR
        is_blind = person("is_blind", year)
        joint_budget = person("ne_aabd_couple_rate_applies", period)
        earned = where(joint_budget, _ssi_couple_total(person, year, earned), earned)
        unearned = max_(
            0,
            where(joint_budget, _ssi_couple_total(person, year, unearned), unearned),
        )
        blind_budget = where(
            joint_budget, _ssi_couple_total(person, year, is_blind) > 0, is_blind
        )

        in_medical_facility = (
            person("ne_aabd_living_arrangement", period)
            == NEAABDLivingArrangement.LONG_TERM_CARE
        )
        general_disregard = where(in_medical_facility, 0, p.general)
        unused_general = max_(0, general_disregard - unearned)
        earned_disregard = where(blind_budget, p.blind_earned, p.earned)
        countable_earned = (
            max_(0, earned - unused_general - earned_disregard)
            * p.earned_countable_rate
        )
        net_income = max_(0, unearned - general_disregard) + countable_earned
        return where(joint_budget, net_income / 2, net_income)
