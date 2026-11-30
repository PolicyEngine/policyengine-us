from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import (
    railroad_benefits_after_one_time_exclusions,
)


class dc_ccsp_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "Railroad benefits counted by the DC Child Care Subsidy Program"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=13",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title45/html/USCODE-2023-title45-chap9-subchapIV-sec231a.htm",
    )
    documentation = (
        "Railroad benefits after deducting permanent disability payments in "
        "railroad_disability_benefits and the nonrecurrent payments in "
        "dc_ccsp_nonrecurrent_railroad_benefits. Project only the recurring share "
        "when gross benefits are inferred from an earlier year."
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        recurring = railroad_benefits_after_one_time_exclusions(
            person, period, "dc_ccsp_nonrecurrent_railroad_benefits"
        )
        disability = person("railroad_disability_benefits", period)
        return max_(recurring - max_(disability, 0), 0)
