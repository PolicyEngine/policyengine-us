from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ny.tax.income.adjusted_gross_income.ny_inherited_pension_income import (
    inherited_pension_and_remainder,
)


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
        # Own and deceased spouse's pensions share one $20,000 limit
        "https://www.tax.ny.gov/pit/file/information_for_seniors.htm",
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
        nonqualifying = max_(
            person("ny_pension_exclusion_nonqualifying_income", period), 0
        ) + max_(
            person("ny_pension_exclusion_one_time_nonqualifying_income", period), 0
        )
        pension_income = pension_income - min_(nonqualifying, max_(pension_income, 0))
        # A person reaches 59½ only once. Use only payments entered for
        # this year, even if Core carries a previous year's input forward.
        early_payments = 0
        if has_input_for_period(
            person.simulation, "ny_pension_income_before_exclusion_age", period
        ):
            early_payments = max_(
                person("ny_pension_income_before_exclusion_age", period), 0
            )
        age = person("age", period)
        transition_year = age < p.min_age + 1
        early_payments = transition_year * early_payments
        # Without a share we do not know the remaining allowance or which
        # payments followed the decedent's qualifying birthday. Keep the
        # ordinary age test on all income for that person.
        share = person("ny_pension_exclusion_beneficiary_share", period).astype(
            np.float64
        )
        pension_income = pension_income.astype(np.float64)
        inherited = person("ny_inherited_pension_income", period)
        # An explicit amount in another family replaces the formula for the
        # whole array. Restore inference only for people missing an amount.
        missing = inherited < 0
        entered = has_input_for_period(
            person.simulation, "ny_inherited_pension_income", period
        )
        inferred = missing | (not entered)
        if np.any(missing) or np.any(inferred & (early_payments > 0)):
            estimate, remainder = inherited_pension_and_remainder(person, period)
            inherited = where(missing, estimate, inherited)
            # Early payments are the survivor's own. Keep at least the
            # survivor income that cannot fit on line 26 or in exempt pensions.
            limit = max_(max_(pension_income, 0) - early_payments, remainder)
            inherited = where(inferred, min_(inherited, limit), inherited)
        inherited_income = where(
            share >= 0, min_(inherited, max_(pension_income, 0)), 0
        )
        # The deceased worker's age governs inherited payments (IT-201 line 29).
        own_income = pension_income - inherited_income
        own_income = own_income - min_(early_payments, max_(own_income, 0))
        of_age = age >= p.min_age
        exclusion = of_age * own_income + min_(inherited_income, max_(share, 0) * p.cap)
        # The exclusion applies only to pensions included in federal AGI.
        # Dependents' pensions are not; they report them on their own return.
        non_dependent = ~person("is_tax_unit_dependent", period)

        return non_dependent * min_(exclusion, p.cap)
