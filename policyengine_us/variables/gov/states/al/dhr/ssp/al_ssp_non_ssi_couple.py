from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class al_ssp_non_ssi_couple(Variable):
    value_type = bool
    entity = Person
    label = "Alabama SSP non-SSI couple budget applies"
    definition_period = MONTH
    defined_for = "al_ssp_non_ssi"
    reference = "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=106"

    def formula(person, period):
        spouse = _ssi_spouse_index(person, period)
        non_ssi = person("al_ssp_non_ssi", period)
        return (spouse >= 0) & non_ssi[np.maximum(spouse, 0)]
