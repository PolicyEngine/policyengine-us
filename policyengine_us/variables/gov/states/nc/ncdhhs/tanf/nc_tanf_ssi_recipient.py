from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class nc_tanf_ssi_recipient(Variable):
    value_type = bool
    entity = Person
    label = "SSI recipient left out of the North Carolina Work First budget unit"
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        # PDF pages 1-2, 48
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=1"
    )

    def formula(person, period, parameters):
        # WF-114: "Recipients of Supplemental Security Income (parent or child)
        # are excluded from the budget unit." Section XVI makes an ongoing case's
        # lump sum a resource, not income, after the month it arrives. SSI spreads
        # a railroad lump sum over the year, so test receipt without the award.
        without_awards = without_railroad_lump_sums(person, period)
        ssi = without_awards("ssi", period)
        # An entered amount leaves zero for everybody without an entry
        # (Core #810). For them the amount that the model calculates decides.
        months = period.get_subperiods(MONTH)
        if any(has_input_for_period(person.simulation, "ssi", m) for m in months):
            own = np.any([reported(person, "ssi", m) for m in months], axis=0)
            calculated = person("takes_up_ssi_if_eligible", period) * without_awards(
                "ssi_if_takes_up", period
            )
            ssi = where(own, ssi, calculated)
        return (ssi > 0) | person("receives_ssi", period)
