from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    keeps_tea_grant,
    under_age_limit,
)
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
    outside_idaho_tafi_family,
    savings_by_person,
    snap_savings_limit,
    tanf_cash_this_month,
    tanf_income_this_month,
    tea_unit_is_known,
)
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    exceeds_snap_gross_limit,
    snap_monthly_income_standard,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_member_indices,
)

# With more people in doubt than this, there are too many combinations to try.
MOST_IN_DOUBT = 6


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
    age_limit = p.states.ar.dhs.tea.eligibility.child_age_limit
    # A minor parent can belong to the unit without being a qualifying child.
    minor_member = person("ar_tea_unit_member", period) & under_age_limit(
        person, period, age_limit
    )
    disregarded = (person("ar_tea_qualifying_child", period) | minor_member) & (
        person("ar_tea_gross_earned_income", period) == 0
    )
    wages = add(
        person,
        period,
        ["snap_earned_income_person", "snap_gross_self_employment_income_person"],
    )
    counted = ~person("snap_excluded_child_earner", period) * person(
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


def passes_if_child(spm_unit, period, parameters, outside):
    """Whether an Arkansas household can get SNAP if an unshown child belongs to the unit.

    TEA leaves out a child's wages, so only the child's savings and other income can end
    the grant. While there is a grant, SNAP leaves out the savings of everybody in the
    unit. If nobody else is outside, the household is categorically eligible, and wages
    don't matter either. Otherwise it has to pass the ordinary tests, with this month's
    grant as income. An unshown parent may join too.

    Some of the people in doubt may belong to the unit and others not, so every
    combination is tried. With more than ``MOST_IN_DOUBT`` people the household counts as
    before.
    """
    p = parameters(period).gov.usda.snap.income.limit
    person = spm_unit.members
    in_doubt = person("ar_tea_may_be_unshown_child", period) | person(
        "ar_tea_may_be_unshown_parent", period
    )
    savings = savings_by_person(person, period, parameters)
    in_unit = person("ar_tea_unit_member", period)
    counted = person("ar_tea_income_and_resources_count", period)
    of_unit = spm_unit.sum(where(counted, savings, 0))
    total = spm_unit.sum(savings)
    savings_limit = snap_savings_limit(spm_unit, period, parameters)
    aged_or_disabled = spm_unit("has_snap_elderly_disabled_member", period)
    twelfth = tanf_income_this_month(spm_unit, period, parameters)
    without_tea = spm_unit("snap_gross_test_income", period) - twelfth
    income_limit = snap_monthly_income_standard(spm_unit, period, parameters, p.gross)
    # Number the people in doubt in each unit. Bit n of a combination is person n.
    row = np.arange(person.count)
    unit = spm_unit.members_entity_id
    place = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        earlier = (member >= 0) & (member < row) & (unit[member] == unit)
        place = place + (earlier & in_doubt[member])
    number = spm_unit.sum(in_doubt)
    passes = number > MOST_IN_DOUBT
    most = min(int(number.max(initial=0)), MOST_IN_DOUBT)
    for combination in range(2**most):
        joins = in_doubt & ((combination >> place) % 2 == 1)
        joined = spm_unit.sum(where(joins, savings, 0))
        has_grant = keeps_tea_grant(
            spm_unit, period, parameters, of_unit + joined, joins
        )
        income = without_tea + where(has_grant, spm_unit("ar_tea", period), 0)
        within_income = aged_or_disabled | ~exceeds_snap_gross_limit(
            spm_unit, period, parameters, income, income_limit
        )
        left_out = spm_unit.sum(where(in_unit | joins, 0, savings))
        counts = np.round(where(has_grant, left_out, total), 2)
        everybody = has_grant & ~spm_unit.any(outside & ~joins)
        passes = passes | everybody | (within_income & (counts <= savings_limit))
    return passes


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
        "https://www.govinfo.gov/content/pkg/CFR-2025-title7-vol4/pdf/CFR-2025-title7-vol4-sec273-2.pdf#page=28",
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
        # Somebody whom the child's ids don't show may be the other parent, and the
        # parent may be responsible for somebody under 18 without the entries showing
        # it. They would belong to the TEA unit. Then the household counts as before,
        # unless it fails SNAP's tests with them in the unit too.
        if without_cash.any():
            # Children who all qualify only later in the year, under a new law, had no
            # grant before. The doubt doesn't give such a household SNAP.
            january = person(
                "ar_tea_immigration_status_eligible", period.this_year.first_month
            )
            had_child = spm_unit.any(
                person("ar_tea_qualifying_child", period) & january
            )
            for may_belong, passes in (
                ("ar_tea_may_be_unshown_parent", passes_if_parent),
                ("ar_tea_may_be_unshown_child", passes_if_child),
            ):
                in_doubt = (
                    without_cash
                    & had_child
                    & spm_unit.any(outside & person(may_belong, period))
                )
                if in_doubt.any():
                    without_cash = without_cash & ~(
                        in_doubt & passes(spm_unit, period, parameters, outside)
                    )
        # Idaho asks for TAFI, AABD or SSI for everybody (IDAPA 16.03.04.178).
        # Somebody outside the TAFI family has none, so the ordinary tests decide.
        # They also decide beside a legal noncitizen who can't get SNAP or somebody who
        # fails its work rules (.179). An undocumented relative isn't named there.
        # Beside an ineligible student they decide without the student's own money
        # (7 CFR 273.11(d)). The model's savings test would count that money. It also
        # takes a student with a return of their own beside a child under six for a
        # caregiver, who can get SNAP. So the household stays categorically eligible
        # beside anybody in college, as before.
        no_idaho_cash = outside_idaho_tafi_family(person, period, parameters) & (
            ~receives_ssi
        )
        if no_idaho_cash.any():
            status = person("immigration_status", period.this_year)
            undocumented = status == status.possible_values.UNDOCUMENTED
            student = person("is_snap_higher_ed_student", period.this_year)
            tested = no_idaho_cash & ~undocumented & ~student
            without_cash = without_cash | spm_unit.any(tested)
        receives_tanf_cash = spm_unit("receives_tanf", period) | tanf_cash_this_month(
            spm_unit, period, parameters
        )
        # A withheld Nebraska grant covers the ADC unit. The rule needs every
        # member of the household to receive ADC or SSI.
        ne_withheld = spm_unit("ne_adc_has_unissued_grant", period)
        if ne_withheld.any():
            ne_withheld = ne_withheld & spm_unit.all(
                person("ne_adc_unit_member", period)
                | receives_ssi
                | person("is_snap_excluded_member", period)
            )
        receives_qualifying_benefit = (
            all_members_receive_ssi | (receives_tanf_cash & ~without_cash) | ne_withheld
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
