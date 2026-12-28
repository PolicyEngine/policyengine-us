from policyengine_us.model_api import *


class de_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Delaware TANF gross earned income per person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        "https://archive.regulations.delaware.gov/documents/December2002.pdf#page=79",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=9",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/06/Delaware-TANF-State-Plan-2023-2026.pdf#page=6",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/tanf_ffy2012_stateplan.pdf#page=5",
    )

    def formula(person, period, parameters):
        return person("tanf_gross_earned_income", period)

    def formula_2002_10_01(person, period, parameters):
        # Dependent children's earnings don't count, whether or not they attend
        # school.
        is_child = person("de_tanf_is_dependent_child", period)
        return where(is_child, 0, person("tanf_gross_earned_income", period))
