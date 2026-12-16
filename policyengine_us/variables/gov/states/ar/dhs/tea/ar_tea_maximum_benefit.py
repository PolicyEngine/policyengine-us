from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_any,
)


class ar_tea_maximum_benefit(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas TEA maximum benefit"
    unit = USD
    definition_period = MONTH
    reference = (
        # 20 CAR §§ 502-518 and 502-519, PDF pages 126-127.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=126",
        # Arkansas DHS TEA Policy Manual §§ 2360 and 2361, PDF pages 91-92.
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-10.1.24.pdf#page=91",
    )
    defined_for = StateCode.AR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea.payment_standard
        unit_size = spm_unit("spm_unit_size", period.this_year)
        return _payment_for_size(unit_size, p)

    def formula_1997_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea
        person = spm_unit.members
        year = period.this_year
        qualifying_child = person("ar_tea_qualifying_child", period)
        adult = person("monthly_age", period) >= p.eligibility.child_age_limit

        parent_1, parent_2 = co_resident_parent_indices(person, year)
        unit = spm_unit.members_entity_id
        lives_with_parent_in_unit = ((parent_1 >= 0) & (unit[parent_1] == unit)) | (
            (parent_2 >= 0) & (unit[parent_2] == unit)
        )
        # A resident parent link identifies grown children even when they file
        # separately. Use tax-unit dependency when the parent link is missing.
        dependent = lives_with_parent_in_unit | person("is_tax_unit_dependent", year)
        parent_of_qualifying_child = is_parent_of_any(person, year, qualifying_child)
        receives_ssi = person("ssi", period) > 0
        caretaker = (adult & ~dependent) | parent_of_qualifying_child

        included = qualifying_child | (caretaker & ~receives_ssi)
        excluded = spm_unit.sum(~included).astype(int)
        unit_size = spm_unit("spm_unit_size", year) - excluded
        return _payment_for_size(unit_size, p.payment_standard)


def _payment_for_size(unit_size, payment_standard):
    # The payment table starts at one member.
    capped_size = min_(max_(unit_size, 1), payment_standard.max_unit_size)
    return where(unit_size > 0, payment_standard.amount[capped_size], 0)
