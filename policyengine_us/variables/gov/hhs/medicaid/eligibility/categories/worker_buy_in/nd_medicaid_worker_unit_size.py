from policyengine_us.model_api import *


class nd_medicaid_worker_unit_size(Variable):
    entity = Person
    value_type = int
    label = "North Dakota workers with disabilities Medicaid unit size"
    definition_period = MONTH
    documentation = (
        "Report the non-MAGI unit size after the caretaker selects children "
        "under NDAC 75-02-02.1-08(1). The default uses the co-resident "
        "family. Include only selected children when reporting the unit's "
        "countable resources and income."
    )
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=12"
    defined_for = StateCode.ND

    def formula(person, period, parameters):
        return max_(person.family.nb_persons(), 1)
