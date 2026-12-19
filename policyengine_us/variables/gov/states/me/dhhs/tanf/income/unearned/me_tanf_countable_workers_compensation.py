from policyengine_us.model_api import *


class me_tanf_countable_workers_compensation(Variable):
    value_type = float
    entity = Person
    label = "Workers' compensation treated as income by Maine TANF"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.ME
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=108",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=7",
    )

    def formula(person, period, parameters):
        year = period.this_year
        annual_compensation = person("workers_compensation", year)
        # One-time amounts and withholding apply only to the reported month.
        lump_sums = sum(
            max_(person("me_tanf_workers_compensation_lump_sum", month), 0)
            if has_input_for_period(
                person.simulation, "me_tanf_workers_compensation_lump_sum", month
            )
            else 0
            for month in year.get_subperiods(MONTH)
        )
        monthly_regular = (annual_compensation - lump_sums) / MONTHS_IN_YEAR
        withholding = 0
        if has_input_for_period(
            person.simulation, "me_tanf_workers_compensation_withholding", period
        ):
            withholding = person("me_tanf_workers_compensation_withholding", period)
        return max_(monthly_regular - max_(withholding, 0), 0)
