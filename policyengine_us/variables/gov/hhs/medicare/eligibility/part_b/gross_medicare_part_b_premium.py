from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.eligibility.medicare_irmaa_filing_status import (
    annual_irmaa,
)


class gross_medicare_part_b_premium(Variable):
    value_type = float
    entity = Person
    label = "Gross Medicare Part B premium"
    unit = USD
    definition_period = YEAR
    defined_for = "is_medicare_eligible"
    reference = "https://www.medicare.gov/basics/costs/medicare-costs#partB"
    documentation = "Annual Medicare Part B premium before Medicare Savings Program coverage, including any income-related monthly adjustment amount. Based on modified adjusted gross income from 2 years prior, or from the benefit year when gov.simulation.medicare_irmaa_uses_current_year_income is true (medicare_irmaa_magi)."

    def formula(person, period, parameters):
        scales = parameters(period).gov.hhs.medicare.part_b.irmaa
        return person("base_part_b_premium", period) + annual_irmaa(
            person, period, scales
        )
