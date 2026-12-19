from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dphhs.liheap.eligibility._application import (
    application_months,
)


class mt_liheap_receives_ssi(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Receives SSI in the month preceding the Montana LIHEAP application"
    defined_for = StateCode.MT
    reference = (
        "https://rules.mt.gov/policy-library-documents/application/pdf/5475239b875d29ebe7cf1f12b38458830f87a4a18c8dd600b7548603204fccd9#page=1",
        "https://dphhs.mt.gov/assets/hcsd/liheap/LIHEAPmanual.pdf#page=32",
    )

    def formula(person, period, parameters):
        received = person.filled_array(False)
        for applies, application in application_months(person.spm_unit, period):
            prior = application.offset(-1)
            received |= applies & (
                (person("ssi", prior) > 0) | person("receives_ssi", prior)
            )
        return received
