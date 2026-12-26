from policyengine_us.model_api import *


class salt(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "State and local taxes subject to the SALT deduction"
    unit = USD
    reference = "https://www.law.cornell.edu/cfr/text/26/1.164-1#a"

    def formula(tax_unit, period, parameters):
        sources = parameters(
            period
        ).gov.irs.deductions.itemized.salt_and_real_estate.sources
        return tax_unit_non_dep_add(tax_unit, period, sources)
