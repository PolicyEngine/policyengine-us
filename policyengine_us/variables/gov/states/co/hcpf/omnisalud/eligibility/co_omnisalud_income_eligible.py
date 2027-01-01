from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class co_omnisalud_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Colorado OmniSalud income eligibility"
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = [
        "https://connectforhealthco.com/new-customers/omnisalud/",
        "https://connectforhealthco.com/get-started/omnisalud/",
        "https://coloradoimmigrant.org/wp-content/uploads/2024/03/Eng.-OmniSalud-Guide-2024.pdf",
        # C.R.S. 10-16-1203(7) takes household income from 26 USC 36B(d)(2).
        "https://uscode.house.gov/us/usc/t26/s36B/#d-2",
    ]
    documentation = """
    Colorado OmniSalud provides financial assistance (SilverEnhanced Savings)
    to individuals with income below 150% of the Federal Poverty Level. From
    2023 that is the guideline of the year before, and a dependent is tested
    on the income of the return that claims them.
    The family is the return's, without expected children.
    Those with higher income can still enroll but pay full premium.
    """

    def formula(person, period, parameters):
        p = parameters(period).gov.states.co.hcpf.omnisalud.eligibility
        # Use ACA MAGI as the income measure
        income_level = person("medicaid_income_level", period)

        return income_level < p.income_limit

    def formula_2023(person, period, parameters):
        p = parameters(period).gov.states.co.hcpf.omnisalud.eligibility
        size = person("medicaid_household_size", period)
        group = person.household("state_group_str", period)
        # Medicaid expresses income against the current guideline. Colorado's
        # published limits for 2023, 2024, 2026 and 2027 use the preceding
        # year's guideline instead. 2025 takes the same rule.
        level = person("medicaid_income_level", period).astype(np.float64)
        income = np.round(level * fpg(size, group, period, parameters), 2)
        # Medicaid counts expected children. The family of 26 USC 36B(d)(1), whose
        # income state law takes, has only the people on the return.
        family = size - person("medicaid_household_pregnancies", period)
        prior_guideline = fpg(family, group, period, parameters, year_lag=1)
        passes = income < p.income_limit * prior_guideline
        # Medicaid can give a dependent a household of their own. State law
        # counts the income of the whole return, which is the filer's.
        filer = person("is_aca_filer", period)
        return where(filer, passes, person.tax_unit.any(filer & passes))
