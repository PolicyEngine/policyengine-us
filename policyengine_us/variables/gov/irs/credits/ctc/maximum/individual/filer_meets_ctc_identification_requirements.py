from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number


class filer_meets_ctc_identification_requirements(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Filer meets CTC or ODC identification requirements"
    reference = "https://www.irs.gov/pub/irs-pdf/i1040s8.pdf"

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # The combined CTC/ODC is unavailable if any filer lacks an SSN or ITIN.
        return tax_unit.all(~head_or_spouse | has_taxpayer_number(person, period))
