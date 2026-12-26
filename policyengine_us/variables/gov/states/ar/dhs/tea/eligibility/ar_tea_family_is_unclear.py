from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    may_be_grown_sibling,
    receives_ssi,
    under_age_limit,
)


class ar_tea_family_is_unclear(Variable):
    value_type = bool
    entity = SPMUnit
    label = "The entries fit another Arkansas TEA family too"
    documentation = (
        "An adult outside the assistance unit may be a child's parent, an adult counted "
        "as a parent may be a grown sibling, or child support is entered on an adult "
        "whose own income doesn't count. TEA can be another amount for such a family, so "
        "SNAP doesn't follow the grant by month. Parent ids, and support entered on each "
        "child, settle it."
    )
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = (
        # 20 CAR § 502-402(b), PDF page 58.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=58",
        # 20 CAR § 502-506(a)(1), PDF page 108.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=108",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea.eligibility
        person = spm_unit.members
        unclear_adult = person(
            "ar_tea_may_be_unshown_parent", period
        ) | may_be_grown_sibling(person, period, p)
        disregarded = ~under_age_limit(person, period, p.child_age_limit) & (
            receives_ssi(person, period)
            | person("ar_tea_has_protected_ssi_medicaid", period)
        )
        support = person("child_support_received", period).astype(float)
        uncounted = spm_unit.sum(where(disregarded, max_(support, 0), 0)) - add(
            spm_unit, period, ["ar_tea_child_support_through_ssi_parent"]
        )
        return spm_unit.any(unclear_adult) | (np.round(uncounted, 2) > 0)
