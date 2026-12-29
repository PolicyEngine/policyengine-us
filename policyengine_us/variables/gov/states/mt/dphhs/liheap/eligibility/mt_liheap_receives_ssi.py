from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.mt.dphhs.liheap.eligibility._application import (
    application_months,
    prior_reference_periods,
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
        simulation = person.simulation
        received = person.filled_array(False)
        for applies, application in application_months(person.spm_unit, period):
            prior, unit_month, _ = prior_reference_periods(simulation, application)
            explicit_prior = prior != unit_month and (
                has_input_for_period(simulation, "ssi", prior)
                or has_input_for_period(simulation, "receives_ssi", prior)
            )
            ssi_month = prior if explicit_prior else unit_month
            has_ssi_amount = (
                (person("ssi", ssi_month) > 0)
                if not explicit_prior
                or has_input_for_period(simulation, "ssi", ssi_month)
                else person.filled_array(False)
            )
            received |= applies & (has_ssi_amount | person("receives_ssi", ssi_month))
        return received
