from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


def qualified_members(person, period, parameters):
    name = "is_citizen_or_legal_immigrant"
    entered = reported(person, name, period)
    qualified = person(name, period)
    if np.any(entered) and not np.all(entered):
        # Restore the federal qualification formula for blank rows only.
        status = person("immigration_status", period).decode_to_str()
        p = parameters(period).gov.dhs.immigration
        by_status = (status == "CITIZEN") | np.isin(
            status, p.qualified_noncitizen_status
        )
        qualified = where(entered, qualified, by_status)
    return qualified


class nj_liheap_household_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    label = "New Jersey LIHEAP qualified household size"
    defined_for = StateCode.NJ
    reference = (
        # PDF pages 5, 6, 10.
        "https://www.nj.gov/dca/dhcr/offices/docs/FY2026%20LIHEAP%20Handbook%20.pdf#page=5",
    )
    documentation = (
        "Qualified SPM members approximate the economic household. The federal "
        "qualified-noncitizen indicator is used without SNAP-specific bars. Foster "
        "residents, tax-dependent students away at school, and separate roomer/boarder "
        "households require correct SPM membership; not all protected immigration "
        "statuses have an enum choice."
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.sum(qualified_members(spm_unit.members, period, parameters))
