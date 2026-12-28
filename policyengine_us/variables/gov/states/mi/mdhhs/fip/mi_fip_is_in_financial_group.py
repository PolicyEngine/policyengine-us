from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.fip._family import (
    lives_with_parent,
    spouse_index,
)


class mi_fip_is_in_financial_group(Variable):
    value_type = bool
    entity = Person
    label = "Income and assets count for Michigan FIP"
    documentation = (
        "SSI recipients' income, assets and needs are not considered. A grown "
        "son or daughter who is not a dependent child, a parent, a spouse or "
        "pregnant is outside the group of the parent they live with. The model "
        "sees that only when parent_1_id or parent_2_id names the parent, and "
        "otherwise counts everyone in the SPM unit. Enter marital units when a "
        "grown child's spouse lives in the unit: without them the model can "
        "miss the couple."
    )
    definition_period = MONTH
    default_value = True
    # PDF pages 5-8
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/210.pdf#page=5"
    )
    defined_for = StateCode.MI

    def formula_2017(person, period, parameters):
        year = period.this_year
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        grown_child = (
            lives_with_parent(person, period, person.spm_unit)
            & ~person("mi_fip_meets_dependent_child_age_limit", year)
            & ~person("is_parent", year)
            & ~person("is_pregnant", period)
            & (spouse_index(person, period) < 0)
        )
        return ~receives_ssi & ~grown_child
