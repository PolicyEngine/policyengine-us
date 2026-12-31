from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums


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
        return (without_awards("ssi", period) > 0) | person("receives_ssi", period)
