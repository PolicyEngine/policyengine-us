from policyengine_us.model_api import *


class ny_inherited_pension_income(Variable):
    value_type = float
    entity = Person
    label = "New York line 29 pension income received as a beneficiary"
    unit = USD
    documentation = (
        "Part of the pension and annuity income on Form IT-201 line 29 that "
        "a deceased person earned. Without an entry, the model reads it from "
        "pension_survivors as far as the other pension entries show it. Enter "
        "it if the person has pensions of their own too."
    )
    definition_period = YEAR
    defined_for = StateCode.NY
    # 2025 Form IT-201-I, line 29, "Beneficiaries"
    reference = "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=10"

    def formula(person, period, parameters):
        def cents(name):
            amount = person(name, period).astype(np.float64)
            return np.round(max_(amount, 0) * 100)

        survivor = cents("pension_survivors")
        exempt = cents("tax_exempt_pension_income")
        other_state = cents("other_state_public_pension_income")
        line_26 = max_(cents("taxable_public_pension_income") - other_state, 0)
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

        # pension_survivors does not say which pension is inherited. An equal
        # amount shows it. Otherwise only what can be neither on line 26 nor
        # tax-exempt is certain to be on line 29. Two kinds of entries show, or
        # may show, that a tax-exempt part is missing: more than all pensions
        # together, or a little more than line 26. They count for nothing until
        # that part is entered.
        inherited = select(
            [
                survivor > line_26 + line_29 + exempt + one_dollar,
                matches(line_26) | matches(0),
                matches(other_state),
                matches(private),
                matches(line_26 + line_29),
                (exempt == 0) & (survivor - line_26 < survivor / 3),
            ],
            [0, 0, other_state, private, line_29, 0],
            default=max_(survivor - line_26 - exempt, 0),
        )
        return min_(inherited, line_29) / 100
