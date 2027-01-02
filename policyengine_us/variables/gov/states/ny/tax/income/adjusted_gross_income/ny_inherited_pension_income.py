from policyengine_us.model_api import *


class ny_inherited_pension_income(Variable):
    value_type = float
    entity = Person
    label = "New York line 29 pension income received as a beneficiary"
    unit = USD
    documentation = (
        "Part of the pension and annuity income on Form IT-201 line 29 that "
        "a deceased person earned. Without an entry, the model reads it from "
        "pension_survivors as far as the other pension entries show it. "
        "Without an entry, the exclusion leaves room for early payments in "
        "ny_pension_income_before_exclusion_age because those are the "
        "person's own. Enter "
        "the taxable inherited amount if line 26 could cover the survivor "
        "pension or the person has pensions of their own too."
    )
    definition_period = YEAR
    # Distinguish an omitted amount from an explicit zero in mixed inputs.
    default_value = -1
    defined_for = StateCode.NY
    # 2025 Form IT-201-I, line 29, "Beneficiaries"
    reference = "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=10"

    def formula(person, period, parameters):
        return infer_inherited_pension(person, period)


def infer_inherited_pension(person, period):
    inherited, _ = inherited_pension_and_remainder(person, period)
    return inherited


def inherited_pension_and_remainder(person, period):
    def cents(name):
        amount = person(name, period).astype(np.float64)
        return np.round(max_(amount, 0) * 100)

    survivor = cents("pension_survivors")
    exempt = cents("tax_exempt_pension_income")
    other_state = cents("other_state_public_pension_income")
    line_26 = max_(cents("taxable_public_pension_income") - other_state, 0)
    remainder = max_(survivor - line_26 - exempt, 0)
    private = max_(cents("taxable_pension_income") - line_26 - other_state, 0)
    line_29 = other_state + private
    # Each entry is rounded, and projected to later years, on its own.
    one_dollar = 100

    def matches(pension):
        # The entry can be the whole pension or only its taxable part.
        difference = survivor - pension
        return (np.abs(difference) <= one_dollar) | (
            np.abs(difference - exempt) <= one_dollar
        )

    # pension_survivors does not say which pension is inherited. Line 26
    # takes precedence over a match on line 29. Two kinds of entries show, or
    # may show, that a tax-exempt part is missing: more than all pensions
    # together, or a little more than line 26. They count for nothing until
    # that part is entered.
    inherited = select(
        [
            survivor > line_26 + line_29 + exempt + one_dollar,
            (survivor <= line_26) | matches(line_26) | matches(0),
            matches(other_state),
            matches(private),
            matches(line_26 + line_29),
            (exempt == 0) & (survivor - line_26 < survivor / 3),
        ],
        [0, 0, other_state, private, line_29, 0],
        default=remainder,
    )
    return min_(inherited, line_29) / 100, remainder / 100
