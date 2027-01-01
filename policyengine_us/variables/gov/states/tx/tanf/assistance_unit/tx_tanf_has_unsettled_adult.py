from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.assistance_unit._other_adults import (
    other_adults,
)


class tx_tanf_has_unsettled_adult(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Texas TANF family with a filer who may not be a parent of the children"
    documentation = (
        "True if a filer on another return than a child is unlikely to be the child's "
        "parent, but tx_tanf_outside_adult doesn't leave them out. Unlikely parents "
        "include filers with blank answers less than 16 years apart from a "
        "claiming parent at least 16 years older than the child. Other signs "
        "include a gap of at least 16 years between filers unless the other "
        "filer is the entered partner, being less than 16 years older than "
        "the child beside an older parent, or having no positive count or "
        "parent entry when the claiming parent reports children. Filers may "
        "also be ruled out, live beside a couple who claim the child, or go unnamed "
        "by a child who names somebody else at home. The model counts such a filer as "
        "a parent, so the four months of tx_tanf_four_month_grant don't apply. Two "
        "parent IDs for each child settle it."
    )
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-220-tanf",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-104",
    )
    defined_for = StateCode.TX

    def formula_2016_01_01(spm_unit, period, parameters):
        _, unsettled = other_adults(spm_unit.members, period, parameters)
        return spm_unit.any(unsettled)
