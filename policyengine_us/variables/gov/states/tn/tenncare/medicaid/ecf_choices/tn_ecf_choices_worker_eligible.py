from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class tn_ecf_choices_worker_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Tennessee's ECF CHOICES Working Disabled Group"
    definition_period = MONTH
    defined_for = StateCode.TN
    documentation = (
        "Monthly screen for the TennCare III section 1115 waiver, expenditure "
        "authority 22. It requires verified waiver conditions and receipt of "
        "home and community-based services. Supply the agency's assessed "
        "income and resources where parental or spousal rules apply. This "
        "group receives TennCare Standard benefits under STC 29(b)."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.06",
        # PDF pages 16, 37, 46-47, 50-51, 194, 196
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/tn-tenncare-iii-1115-overlay-09252026.pdf#page=16",
    )

    def formula_2026(person, period, parameters):
        verified = person("tn_ecf_choices_worker_requirements_met", period)
        if not verified.any():
            return verified
        year = period.this_year
        p = parameters(period).gov.states.tn.tenncare.medicaid.ecf_choices.worker
        setting = person("medicaid_ltss_setting", period)
        services = (
            person("receives_medicaid_long_term_care_services", year)
            & (setting == setting.possible_values.HCBS)
            & ~person("is_in_medicaid_facility", period)
        )
        # Rule .08(6)(d)3(v) tests disability without the SSI substantial
        # gainful activity screen, since earnings are disregarded for SSI.
        worker = (
            (person("monthly_age", period) >= p.minimum_age)
            & (person("tn_ecf_choices_worker_earnings", period) > 0)
            & (person("meets_ssi_disability_criteria", year) | person("is_blind", year))
            & ~person("receives_ssi", period)
            & (person("ssi", period) <= 0)
        )
        # STC 20(h)(ii)(D) refers to family income. Rule .06(3)(g)7
        # defines the ECF household as the applicant alone. Rule .08(6)(d)5
        # applies the couple rate only to the separate SSI test.
        limit = (
            p.income_limit
            * fpg(1, "CONTIGUOUS_US", period, parameters)
            / MONTHS_IN_YEAR
        )
        fbr = parameters(period).gov.ssa.ssi.amount
        spouse = person("is_ssi_married_and_co_resident", year)
        deemed = spouse & person("tn_ecf_choices_worker_spousal_deeming", period)
        ssi_limit = where(deemed, fbr.couple, fbr.individual)
        income = person("tn_ecf_choices_worker_countable_income", period)
        ssi_income = person("tn_ecf_choices_worker_ssi_income", period)
        resources = person("tn_ecf_choices_worker_resources", period)
        return (
            p.in_effect
            & verified
            & services
            & worker
            & person("is_medicaid_immigration_status_eligible", year)
            & (income >= 0)
            & (income <= limit)
            & (ssi_income >= 0)
            & (ssi_income < ssi_limit)
            & (resources >= 0)
            & (resources <= p.resource_limit)
        )
