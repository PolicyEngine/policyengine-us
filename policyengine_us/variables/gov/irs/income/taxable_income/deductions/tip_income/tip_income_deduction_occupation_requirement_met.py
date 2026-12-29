from policyengine_us.model_api import *


def is_sstb_for_tip_income_deduction(person, period):
    return person("business_is_sstb", period) | (
        person("sstb_self_employment_income", period) != 0
    )


class tip_income_deduction_occupation_requirement_met(Variable):
    value_type = bool
    entity = Person
    label = "Occupation requirement met for the tip income deduction"
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=101",
        "https://www.irs.gov/irb/2026-18_IRB#TD-10044",
        # PDF pages 15-16, 18
        "https://www.irs.gov/pub/irs-drop/n-25-69.pdf#page=15",
    )
    documentation = (
        "A person meets the occupation requirement if they received tips "
        "in a Treasury-listed tipped occupation and not in the course of "
        "a specified service trade or business. A scenario may apply the "
        "IRS transition relief for listed occupations."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.deductions.tip_income
        code = person("treasury_tipped_occupation_code", period)
        in_listed_occupation = np.isin(code, p.listed_occupation_codes)
        # Candidate: us:qualified-tips-sstb-transition
        if p.in_effect and p.sstb_transition_relief:
            return in_listed_occupation
        return in_listed_occupation & ~is_sstb_for_tip_income_deduction(person, period)
