from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class co_omnisalud_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Colorado OmniSalud income eligibility"
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = [
        "https://leg.colorado.gov/sites/default/files/images/olls/crs2024-title-10.pdf#page=1000",
        "https://www.law.cornell.edu/uscode/text/26/36B#d",
        "https://connectforhealthco.com/new-customers/omnisalud/",
        "https://connectforhealthco.com/get-started/omnisalud/",
        "https://coloradoimmigrant.org/wp-content/uploads/2024/03/Eng.-OmniSalud-Guide-2024.pdf",
    ]
    documentation = """
    Colorado OmniSalud provides financial assistance (SilverEnhanced Savings)
    to individuals with income below 150% of the Federal Poverty Level. From
    2023 that is the guideline of the year before.
    From 2023, dependent adults use the income and family size of the
    return that claims them.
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
        # published limits for 2024 and 2027 use the preceding year's guideline
        # instead. The other years from 2023 on take the same rule.
        level = person("medicaid_income_level", period).astype(np.float64)
        income = np.round(level * fpg(size, group, period, parameters), 2)
        prior_guideline = fpg(size, group, period, parameters, year_lag=1)
        meets_limit = income < p.income_limit * prior_guideline
        # C.R.S. 10-16-1203(7) takes household income from 26 U.S.C. 36B(d)(2),
        # the income of the return. Medicaid can take a dependent adult for a
        # household of their own.
        adult_dependent = person("is_tax_unit_dependent", period) & (
            person("age", period) > p.child_max_age
        )
        if not adult_dependent.any():
            return meets_limit
        tax_unit = person.tax_unit
        return_income = np.round(tax_unit("aca_magi", period).astype(np.float64), 2)
        return_limit = p.income_limit * tax_unit("aca_fpg", period)
        return where(adult_dependent, return_income < return_limit, meets_limit)
