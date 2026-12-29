from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    before_combined_limit,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class sc_ssi_state_supplement_pna(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "South Carolina SSI State Supplement personal needs allowance"
    unit = USD
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=28",
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=29",
        "https://img1.scdhhs.gov/mppm/SCMPPM/Section_100.docx",
        "https://www.scdhhs.gov/sites/dhhs/files/%282022-12-22%29%20Rate%20Information%20-%20OSS%20Payment%20Rates%20-%20Medicaid%20Bulletin%20%281%29.pdf",
        "https://www.scdhhs.gov/communications/social-security-and-supplemental-security-income-cost-living-adjustment-increases-0",
    )
    defined_for = "sc_ssi_state_supplement_eligible"

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.sc.scdhhs.ssi_state_supplement.personal_needs_allowance
        ssi_only = (
            before_combined_limit(
                person, period, "sc_ssi_state_supplement_countable_income"
            )
            == 0
        )
        return where(ssi_only, p.ssi_only, p.other_income)

    def formula_2023_01_01(person, period, parameters):
        p = parameters(
            period
        ).gov.states.sc.scdhhs.ssi_state_supplement.personal_needs_allowance
        # Manual section 103.10: the higher amount goes to a resident who
        # "receives any income from other sources", before SSI's disregards.
        countable = (
            before_combined_limit(
                person, period, "sc_ssi_state_supplement_countable_income"
            )
            != 0
        )

        year = period.this_year
        own_earned = person("ssi_earned_income", year) > 0
        own_unearned = person("ssi_unearned_income", year) > 0

        # Without a couple's budget, the marital amounts are the resident's own
        # income of the month: an entered month, or a twelfth of the year. A
        # year whose months are all zero can come from another person's entry
        # in the same calculation, so the year's own income then decides.
        month_income = where(
            add(person, year, ["ssi_marital_earned_income"]) > 0,
            person("ssi_marital_earned_income", period) > 0,
            own_earned,
        ) | where(
            add(person, year, ["ssi_marital_unearned_income"]) > 0,
            person("ssi_marital_unearned_income", period) > 0,
            own_unearned,
        )

        # A couple's marital amounts combine both spouses, so read each
        # person's own income of the year.
        couple = person("ssi_couple_computation_applies", period)
        own_income = own_earned | own_unearned
        # 126-920(B) treats two spouses in such homes as individuals. Half of
        # the couple's countable income then says nothing about the spouse who
        # has only SSI, unless the entries give neither of them an income.
        spouse = np.maximum(_ssi_spouse_index(person, year), 0)
        in_home = person("is_in_residential_care_facility", period)
        both_in_homes = couple & in_home & in_home[spouse]
        shows_whose_income = own_income | own_income[spouse]
        countable_is_own = countable & ~(both_in_homes & shows_whose_income)

        has_other_income = where(couple, own_income, month_income) | countable_is_own
        return where(has_other_income, p.other_income, p.ssi_only)
