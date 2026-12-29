from policyengine_us.model_api import *


class gross_medicare_part_a_premium_if_enrolled(Variable):
    value_type = float
    entity = Person
    label = "Gross Medicare Part A premium for covered months"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/406.32#f",
        "https://www.law.cornell.edu/cfr/text/42/406.26",
        # PDF pages 42-43
        "https://www.cms.gov/files/document/r7spmp.pdf#page=42",
    )
    documentation = (
        "Part A premium for a month of Part A coverage, including a month in "
        "which the state buys a Qualified Medicare Beneficiary into premium "
        "Part A. Every state is treated as a Part A buy-in state; group-payer "
        "states, where enrollment waits for an enrollment period, are not "
        "modeled."
    )

    def formula(person, period, parameters):
        # 42 CFR 406.26(a)(3): a state with a Part A buy-in agreement enrolls a
        # Part B enrollee who qualifies for QMB in premium Part A and pays
        # the premium, so a QMB month is covered even without reported Part A.
        bought_in = person("medicare_part_b_enrolled", period.this_year) & person(
            "is_qmb_eligible", period
        )
        covered = person("medicare_part_a_enrolled", period) | bought_in
        return covered * person("base_part_a_premium", period)
