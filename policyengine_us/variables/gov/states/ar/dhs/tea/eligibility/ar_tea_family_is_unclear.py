from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    may_be_grown_sibling,
    paired_by_return_only,
    receives_ssi,
    under_age_limit,
    waits_for_support,
)


class ar_tea_family_is_unclear(Variable):
    value_type = bool
    entity = SPMUnit
    label = "The entries fit another Arkansas TEA family too"
    documentation = (
        "An adult outside the assistance unit may be a child's parent, somebody under 18 "
        "outside it may be a child of the family, an adult counted as a parent may be a "
        "grown sibling, or child support is entered on an adult "
        "whose own income doesn't count and decides whether there is a grant. TEA can be "
        "another amount for such a family, so SNAP doesn't follow the grant by month. "
        "Parent ids, and support entered on each child, settle it. The same goes for a "
        "home with two TEA families, because the model has one unit for both, and for "
        "two adults whom only a return pairs, because one of them can be a grown "
        "dependent."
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
        p = parameters(period).gov.states.ar.dhs.tea
        person = spm_unit.members
        # Somebody who only waits for clear support would be the child's second parent.
        # So nobody else is, and the grant without them is known by month.
        waits = spm_unit.any(waits_for_support(person, period))
        may_be_parent = person("ar_tea_may_be_unshown_parent", period)
        unclear_adult = (
            (may_be_parent & ~spm_unit.project(waits))
            | may_be_grown_sibling(person, period, p.eligibility)
            | (
                paired_by_return_only(person, period)
                & person("ar_tea_unit_member", period)
            )
        )
        may_be_child = person("ar_tea_may_be_unshown_child", period)
        minor = under_age_limit(person, period, p.eligibility.child_age_limit)
        disregarded = ~minor & (
            receives_ssi(person, period)
            | person("ar_tea_has_protected_ssi_medicaid", period)
        )
        support = person("child_support_received", period).astype(float)
        uncounted = spm_unit.sum(where(disregarded, max_(support, 0), 0)) - add(
            spm_unit, period, ["ar_tea_child_support_through_ssi_parent"]
        )
        support_decides = np.round(uncounted, 2) > 0
        # The lists of wages and other income start in July 2010. Before that nothing
        # shows whether the support decides.
        if support_decides.any() and period.start >= (2010, 7, 1):
            income = spm_unit("ar_tea_countable_income", period).astype(float)
            limit = p.income.income_limit
            support_decides = (
                support_decides
                & (np.round(income, 2) <= limit)
                & (np.round(income + uncounted, 2) > limit)
            )
        return (
            spm_unit.any(unclear_adult | may_be_child)
            | (support_decides & ~waits)
            | spm_unit("ar_tea_has_other_family", period.this_year)
        )
