from policyengine_us.model_api import *


class nc_scca_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Carolina Subsidized Child Care Assistance program countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=11"
    defined_for = StateCode.NC

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states.nc.ncdhhs.scca.income.sources
        person = spm_unit.members
        active = person("nc_scca_works_in_partnership", period)
        partnership = person("partnership_income", period.this_year)
        return (
            add(spm_unit, period, sources)
            + spm_unit.sum(active * partnership) / MONTHS_IN_YEAR
        )
