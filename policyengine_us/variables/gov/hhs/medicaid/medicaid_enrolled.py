from policyengine_us.model_api import *


class medicaid_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid enrolled"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396a/",
        "https://www.medicaid.gov/CHIP/Downloads/RI-22-0025.pdf#page=4",
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(f)(1)(ii)(B)",
    )
    defined_for = "is_medicaid_eligible"

    def formula(person, period, parameters):
        takes_up = person("takes_up_medicaid_if_eligible", period)
        retained_chip = person(
            "ri_chip_postpartum_eligible", period.first_month
        ) & person("takes_up_chip_if_eligible", period)
        # A person whose Marketplace coverage got advance premium tax credit
        # payments was found not eligible for Medicaid by the Exchange (45
        # CFR 155.305(f)(1)(ii)(B)) and is enrolled in that plan instead.
        marketplace_with_advance_payments = person(
            "aca_advance_ptc_paid_on_eligible_estimate", period
        )
        months = person("medicaid_coverage_months_if_enrolled", period)
        return (
            takes_up
            & ~retained_chip
            & ~marketplace_with_advance_payments
            & (months > 0)
        )
