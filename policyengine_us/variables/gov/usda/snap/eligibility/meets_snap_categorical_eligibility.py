from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
    tanf_cash_this_month,
    tanf_income_this_month,
    tea_unit_is_known,
)
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    exceeds_snap_gross_limit,
    snap_monthly_income_standard,
)


def passes_if_parent(spm_unit, period, parameters, outside):
    """Whether an Arkansas household can get SNAP if an unshown parent lives in it.

    That parent belongs to the TEA unit. So either the family keeps its grant, and SNAP
    leaves out the savings of the parent too, or the parent's income or savings end the
    grant, and the ordinary SNAP tests decide without it. TEA leaves out a child's wages,
    so they can't end the grant and don't count here. ``outside`` marks the people who
    aren't shown as recipients.
    """
    p = parameters(period).gov
    snap = p.usda.snap
    person = spm_unit.members
    disregarded = person("ar_tea_qualifying_child", period) & (
        person("ar_tea_gross_earned_income", period) == 0
    )
    wages = add(
        person,
        period,
        ["snap_earned_income_person", "snap_gross_self_employment_income_person"],
    )
    counted = person("snap_countable_earner", period) * person(
        "snap_income_counted_share", period
    )
    child_wages = spm_unit.sum(where(disregarded, wages * counted, 0))
    aged_or_disabled = spm_unit("has_snap_elderly_disabled_member", period)
    income = (
        spm_unit("snap_gross_test_income", period)
        - tanf_income_this_month(spm_unit, period, parameters)
        - child_wages
    )
    income_limit = snap_monthly_income_standard(
        spm_unit, period, parameters, snap.income.limit.gross
    )
    within_income = aged_or_disabled | ~exceeds_snap_gross_limit(
        spm_unit, period, parameters, income, income_limit
    )
    savings_limit = where(
        aged_or_disabled,
        snap.asset_test.limit.elderly_disabled,
        snap.asset_test.limit.standard,
    )
    receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    savings = add(person, period.this_year, snap.asset_test.sources).astype(float)
    savings = where(receives_ssi, 0, max_(savings, 0))
    total = spm_unit.sum(savings)
    of_others = spm_unit.sum(where(outside, savings, 0))
    in_unit = np.round(spm_unit.project(total - of_others) + savings, 2)
    still_outside = np.round(spm_unit.project(of_others) - savings, 2)
    keeps_grant = (
        person("ar_tea_may_be_unshown_parent", period)
        & (in_unit <= p.states.ar.dhs.tea.resources.limit)
        & (still_outside <= spm_unit.project(savings_limit))
    )
    within_savings = (np.round(total, 2) <= savings_limit) | spm_unit.any(keeps_grant)
    return within_income & within_savings


class meets_snap_categorical_eligibility(Variable):
    value_type = bool
    entity = SPMUnit
    label = "SNAP categorical eligibility"
    documentation = "Whether this SPM unit is eligible for SNAP benefits via participation in other programs"
    definition_period = MONTH
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2019-title7/html/USCODE-2019-title7-chap51-sec2014.htm",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(vii)",
    )

    def formula(spm_unit, period, parameters):
        programs = parameters(period).gov.usda.snap.categorical_eligibility
        spm_level_programs = [program for program in programs if program != "ssi"]
        person = spm_unit.members
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        all_members_receive_ssi = spm_unit.all(receives_ssi)
        # 7 CFR 273.2(j)(2)(i)(A) and (E): a household is categorically eligible
        # when "all members" receive cash assistance or SSI. TANF is modeled for
        # the whole SPM unit. Arkansas is the exception: its calculated grant counts
        # only in the months that have one, and somebody outside the TEA unit
        # receives nothing. Entered TANF counts for everybody in a month without a
        # qualifying child, because nothing shows whom it covers. So does TEA in a
        # home with two families.
        unit_is_known = tea_unit_is_known(spm_unit, period)
        without_cash = unit_is_known
        if unit_is_known.any():
            outside = (
                ~person("ar_tea_unit_member", period)
                & ~receives_ssi
                & ~person("is_snap_excluded_member", period)
            )
            without_cash = unit_is_known & spm_unit.any(outside)
        # Somebody whom the child's ids don't show may be the other parent, who
        # belongs to the TEA unit. Then the household counts as before, unless it
        # fails SNAP's tests with that parent in the unit too.
        if without_cash.any():
            # Children who all qualify only later in the year, under a new law, had no
            # grant before. The doubt about a parent doesn't give such a household SNAP.
            january = person(
                "ar_tea_immigration_status_eligible", period.this_year.first_month
            )
            may_have_parent = (
                without_cash
                & spm_unit.any(outside & person("ar_tea_may_be_unshown_parent", period))
                & spm_unit.any(person("ar_tea_qualifying_child", period) & january)
            )
            if may_have_parent.any():
                without_cash = without_cash & ~(
                    may_have_parent
                    & passes_if_parent(spm_unit, period, parameters, outside)
                )
        receives_tanf_cash = spm_unit("receives_tanf", period) | tanf_cash_this_month(
            spm_unit, period, parameters
        )
        receives_qualifying_benefit = all_members_receive_ssi | (
            receives_tanf_cash & ~without_cash
        )
        for program in spm_level_programs:
            receives = add(spm_unit, period, [program]) > 0
            if program == "tanf":
                receives = receives & receives_tanf_cash & ~without_cash
            receives_qualifying_benefit = receives_qualifying_benefit | receives
        # 7 CFR 273.2(j)(2)(vii)(C): no household is categorically eligible
        # if "the head of the household is disqualified for failure to comply
        # with the work requirements in accordance with § 273.7". That is the
        # general work requirement, not the ABAWD time limit (§ 273.24).
        # NOTE: the head is the supplied is_household_head. For § 273.7,
        # 273.1(d)(2) makes the head the principal wage earner unless the
        # household chose an adult parent; that rule needs earnings from the
        # two months before the violation, which the model doesn't hold.
        head_disqualified = spm_unit.any(
            person("is_household_head", period)
            & ~person("meets_snap_general_work_requirements", period)
        )
        return receives_qualifying_benefit & ~head_disqualified
