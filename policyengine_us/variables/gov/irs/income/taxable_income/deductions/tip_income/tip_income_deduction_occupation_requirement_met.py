from policyengine_us.model_api import *


def only_business_is_losing_service(person, period):
    return (
        (person("sstb_self_employment_income", period) < 0)
        & (person("reported_qualified_business_tips", period) <= 0)
        & (person("self_employment_income", period) == 0)
        & (person("farm_operations_income", period) == 0)
        & (person("partnership_income", period) == 0)
        & (person("s_corp_income", period) == 0)
        & (person("partnership_s_corp_income", period) == 0)
        & (person("partnership_self_employment_net_earnings", period) == 0)
    )


def is_sstb_for_tip_income_deduction(person, period):
    service = person("sstb_self_employment_income", period)
    wages = max_(
        person("employment_income", period),
        max_(
            person("irs_employment_income", period),
            person("payroll_tax_gross_wages", period),
        ),
    )
    # A service loss alone does not identify the source of job tips.
    split = person("self_employment_tip_income", period)
    all_from_business = (split < 0) | (split >= person("tip_income", period))
    sole_loss = (
        only_business_is_losing_service(person, period)
        & (wages <= 0)
        & (split != 0)
        & all_from_business
    )
    return person("business_is_sstb", period) | (service > 0) | sole_loss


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
        relief = person("tip_income_sstb_transition_relief_applies", period)
        return in_listed_occupation & (
            relief | ~is_sstb_for_tip_income_deduction(person, period)
        )


class tip_income_sstb_transition_relief_applies(Variable):
    value_type = bool
    entity = Person
    label = "IRS transition relief applies to the tipped occupation"
    definition_period = YEAR
    reference = "https://www.irs.gov/pub/irs-drop/n-25-69.pdf#page=15"

    def formula(person, period, parameters):
        # Candidate: us:qualified-tips-sstb-transition
        p = parameters(period).gov.irs.deductions.tip_income
        if not (p.in_effect and p.sstb_transition_relief):
            return False
        code = person("treasury_tipped_occupation_code", period)
        return np.isin(code, p.listed_occupation_codes)
