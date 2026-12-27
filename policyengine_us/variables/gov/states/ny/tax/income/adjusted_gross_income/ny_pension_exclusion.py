from policyengine_us.model_api import *


class ny_pension_exclusion(Variable):
    value_type = float
    entity = Person
    label = "New York pension exclusion"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        # N.Y. Comp. Codes R. & Regs. tit. 20 § 112.3
        "https://www.law.cornell.edu/regulations/new-york/20-NYCRR-112.3",
        # N.Y. Tax Law § 612(c)(3-a)
        "https://newyork.public.law/laws/n.y._tax_law_section_612",
        # 2025 Form IT-201-I, line 29 and "Married taxpayers"
        "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=9",
        "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=10",
    )

    def formula(person, period, parameters):
        # Fetching values from separate YAML files
        p = parameters(
            period
        ).gov.states.ny.tax.income.agi.subtractions.pension_exclusion

        other_sources = [s for s in p.sources if s != "taxable_private_pension_income"]
        pension_income = (
            add(person, period, other_sources)
            if other_sources
            else np.zeros(person.count, dtype=np.float32)
        )
        if "taxable_private_pension_income" in p.sources:
            # N.Y. Tax Law § 612(c)(3-a) excludes only pensions includible in
            # federal AGI. Reading the federal aggregate taxable_pension_income
            # less only the line 26 pension keeps other states’ pensions on
            # line 29. This calculation handles both
            # component inputs (where taxable_pension_income sums public +
            # private) and aggregate inputs without ever subtracting pension
            # income that Core zero-filled out of federal AGI.
            total_pension = person("taxable_pension_income", period)
            public_pension = max_(
                person("taxable_in_state_and_federal_public_pension_income", period), 0
            )
            pension_income = pension_income + max_(total_pension - public_pension, 0)
        # IT-201 line 29 only allows qualifying payments received after reaching
        # the minimum age. Ignore carried-over early payments after that year.
        nonqualifying = max_(
            person("ny_pension_exclusion_nonqualifying_income", period), 0
        )
        early_payments = max_(
            person("ny_pension_income_before_exclusion_age", period), 0
        )
        transition_year = person("age", period) < p.min_age + 1
        ineligible = nonqualifying + transition_year * early_payments
        pension_income = pension_income - min_(ineligible, max_(pension_income, 0))
        age = person("age", period)
        meets_age_test = age >= p.min_age
        # The exclusion applies only to pensions included in federal AGI.
        # Dependents' pensions are not; they report them on their own return.
        non_dependent = ~person("is_tax_unit_dependent", period)

        return non_dependent * meets_age_test * min_(pension_income, p.cap)
