from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.otda.safety_net_assistance.ny_safety_net_assistance_replaces_family_assistance import (
    reports_safety_net_assistance,
)


class ny_safety_net_assistance_replaces_ssi(Variable):
    value_type = bool
    entity = Person
    label = "New York Safety Net Assistance replaces SSI and its state supplement"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://www.nysenate.gov/legislation/laws/SOS/158"

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        paid = spm_unit("ny_safety_net_assistance", period) > 0
        if not np.any(paid):
            return paid
        identified = (spm_unit.nb_persons() == 1) | reports_safety_net_assistance(
            person, period.this_year
        )
        # Core allocates annual SSP inputs to months. Read only entries,
        # never the calculated supplement, which itself depends on SSI.
        holder = person.get_holder("ny_ssp")
        branch = person.simulation.branch_name
        if period in holder.get_input_periods(branch):
            entered = holder.get_array(period, branch)
            return paid & identified & ~(entered > 0)
        return paid & identified
