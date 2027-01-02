from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_is_assistance_unit_member import (
    receives_ssi,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_parent_of_dependent_child import (
    adult_candidates,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def _income_is_settled(spm_unit, period):
    """An adult and every named parent at home are in the unit, and only
    known parents and children without SSI have income.

    With open relationships everybody counts. Somebody who doesn't belong to the
    unit would take their income along, so the lower rate is certain to be
    nearer only if they have none.
    """
    person = spm_unit.members
    child = person("sd_tanf_dependent_child", period)
    parent = person("sd_tanf_parent_of_dependent_child", period)
    year = period.this_year
    adult = adult_candidates(person, year, child)
    units = spm_unit.members_entity_id
    parent_elsewhere = person.filled_array(False)
    for index in co_resident_parent_indices(person, year):
        parent_elsewhere |= child & (index >= 0) & (units[index] != units)
    # Child support belongs to the child, whoever receives it.
    unearned = person("tanf_gross_unearned_income", period) - person(
        "child_support_received", period
    )
    has_income = (person("tanf_gross_earned_income", period) != 0) | (unearned != 0)
    return (
        spm_unit.any(child)
        & spm_unit.any(adult)
        & ~spm_unit.any(parent_elsewhere)
        & ~spm_unit.any(has_income & ~parent & (~child | receives_ssi(person, period)))
    )


class sd_tanf_is_shared_living(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Dakota TANF shared living arrangement"
    documentation = (
        "With open relationships, the shared rate applies for public housing, "
        "a rent subsidy or an SSI recipient at home (unless homeless) if the unit "
        "includes an adult, no named parent lives in another unit in the home "
        "and only known parents and children without SSI have income. "
        "Entering both parent IDs for each child settles the relationships. "
        "An explicit shared living entry takes precedence."
    )
    definition_period = MONTH
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A01.html"
    defined_for = StateCode.SD

    def formula_2009_12_21(spm_unit, period, parameters):
        year = period.this_year
        household = spm_unit.household
        person = spm_unit.members
        adult = person("age_in_month", period) >= 18
        member = person("sd_tanf_is_assistance_unit_member", period)
        outside_adult = household.sum(adult) > spm_unit.sum(adult & member)
        has_ssi_recipient = household.any(receives_ssi(person, period))
        subsidized = household("is_in_public_housing", year) | spm_unit(
            "receives_housing_assistance", year
        )
        # Other contributions toward shelter costs can be reported with
        # an explicit shared living input.
        homeless = household("is_homeless", year)
        shared = subsidized | (~homeless & (outside_adult | has_ssi_recipient))
        earlier = spm_unit("sd_tanf_uses_earlier_rules", year)
        # ARSD 67:10:05:01(5): these facts make the arrangement shared whoever
        # belongs to the assistance unit.
        certain = subsidized | (~homeless & has_ssi_recipient)
        open_ties = earlier & certain
        # The model's payment tables start in 2015.
        if year.start.year < 2015 or not np.any(open_ties):
            return ~earlier & shared
        return where(earlier, open_ties & _income_is_settled(spm_unit, period), shared)
