from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    keeps_tea_grant,
    other_caretaker,
)
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
    savings_by_person,
    snap_savings_limit,
    tea_unit_is_known,
)


class ar_tea_other_caretaker_would_join(Variable):
    value_type = bool
    entity = SPMUnit
    label = "The other caretaker would join the Arkansas TEA unit"
    documentation = (
        "Two relatives, such as grandparents, file a return with a child whose parents "
        "live elsewhere. Only one of them may join the assistance unit, and they choose "
        "who. The model takes the head. SNAP counts the savings of the one who stays "
        "outside, and of both without a grant. Here they are above SNAP's limit with the "
        "head in the unit and within it with the other one, so the two would choose the "
        "other one. TEA stays as it is."
    )
    definition_period = MONTH
    defined_for = StateCode.AR
    # 20 CAR § 502-402(b)(4), PDF page 58.
    reference = "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=58"

    def formula(spm_unit, period, parameters):
        # SNAP's limit for older people starts in 2021 in the model.
        if period.start < (2021, 1, 1) or not tea_unit_is_known(spm_unit, period).any():
            return False
        person = spm_unit.members
        eligibility = parameters(period).gov.states.ar.dhs.tea.eligibility
        joins, other = other_caretaker(person, period, eligibility)
        if not other.any():
            return False
        savings = savings_by_person(person, period, parameters)
        in_unit = person("ar_tea_unit_member", period)
        counted = person("ar_tea_income_and_resources_count", period)
        outside = spm_unit.sum(where(in_unit, 0, savings))
        inside = spm_unit.sum(where(counted, savings, 0))
        has_grant = spm_unit("ar_tea", period) > 0
        now_counted = where(has_grant, outside, spm_unit.sum(savings))
        limit = snap_savings_limit(spm_unit, period, parameters)
        # What moves into the unit when the two change places.
        swap = other.astype(int) - joins.astype(int)
        moved = spm_unit.sum(swap * savings)
        return (
            spm_unit.any(other)
            & (np.round(now_counted, 2) > limit)
            & (np.round(outside - moved, 2) <= limit)
            & keeps_tea_grant(spm_unit, period, parameters, inside + moved, swap)
        )
