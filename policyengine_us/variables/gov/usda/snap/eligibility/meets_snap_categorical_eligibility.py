from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.non_cash.meets_tanf_non_cash_asset_test import (
    meets_tanf_non_cash_asset_test,
)
from policyengine_us.variables.gov.hhs.tanf.non_cash.meets_tanf_non_cash_gross_income_test import (
    meets_tanf_non_cash_gross_income_test,
)
from policyengine_us.variables.gov.hhs.tanf.non_cash.meets_tanf_non_cash_net_income_test import (
    meets_tanf_non_cash_net_income_test,
)
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    keeps_tea_grant,
    marital_partner,
    under_age_limit,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.usda.snap.eligibility._idaho_left_out_student import (
    left_out_as_student,
)
from policyengine_us.variables.gov.usda.snap.eligibility._idaho_tafi_family import (
    outside_paid_tafi_family,
)
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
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

    The ordinary test counts the child's wages without the grant. Only if the
    grant survives and nobody is sure to stay outside TEA can SNAP leave out
    the child's wages. Otherwise a continuing grant also counts as income.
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
    wages = np.round(person("snap_earned_income_person", period).astype(float), 2)
    wages += np.round(
        person("snap_gross_self_employment_income_person", period).astype(float), 2
    )
    counted = ~person("snap_excluded_child_earner", period) * person(
        "snap_income_counted_share", period
    )
    child_wages = spm_unit.sum(where(disregarded, wages * counted, 0))
    aged_or_disabled = spm_unit("has_snap_elderly_disabled_member", period)
    gross = np.round(spm_unit("snap_gross_test_income", period).astype(float), 2)
    income = gross - np.round(
        tanf_income_this_month(spm_unit, period, parameters).astype(float), 2
    )
    income_limit = snap_monthly_income_standard(
        spm_unit, period, parameters, snap.income.limit.gross
    )
    within_income = aged_or_disabled | ~exceeds_snap_gross_limit(
        spm_unit, period, parameters, income, income_limit
    )
    savings_limit = snap_savings_limit(spm_unit, period, parameters)
    receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    savings = np.zeros(person.count, dtype=float)
    for source in snap.asset_test.sources:
        savings += np.round(person(source, period.this_year).astype(float), 2)
    # 7 CFR 273.11(d) excludes nonhousehold members' savings.
    nonmember = person("is_snap_nonhousehold_member", period)
    savings = where(receives_ssi | nonmember, 0, max_(savings, 0))
    total = spm_unit.sum(savings)
    of_unit = spm_unit.sum(where(outside, 0, savings))
    candidate = outside & person("ar_tea_may_be_unshown_parent", period)
    partner = marital_partner(person, period)
    spouse = (partner >= 0) & candidate[partner]
    stays_outside = spm_unit.any(outside & ~candidate & ~spouse)
    no_grant = ~person("ar_tea_unit_member", period)

    # One position selects at most one possible parent in each SPM unit.
    keeps_grant = np.zeros(spm_unit.count, dtype=bool)
    for position in np.unique(spm_unit.members_position[candidate]):
        joins = candidate & (spm_unit.members_position == position)
        joined = spm_unit.sum(where(joins, savings, 0))
        has_grant = keeps_tea_grant(
            spm_unit, period, parameters, of_unit + joined, joins, possible_parent=True
        )
        left_out = spm_unit.sum(where(outside & ~joins, savings, 0))
        nonrecipients = spm_unit.sum(where(no_grant & ~joins, savings, 0))
        left_out = where(stays_outside, nonrecipients, left_out)
        keeps_grant |= (
            spm_unit.any(joins) & has_grant & (np.round(left_out, 2) <= savings_limit)
        )

    ordinary = within_income & (np.round(total, 2) <= savings_limit)
    # Leave out the child's wages only if the grant survives and nobody
    # is certain to stay outside TEA (7 CFR 273.2(j)(2)(i)).
    grant_income = where(stays_outside, gross, income - child_wages)
    with_grant = aged_or_disabled | ~exceeds_snap_gross_limit(
        spm_unit, period, parameters, grant_income, income_limit
    )
    return ordinary | (keeps_grant & with_grant)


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
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(iv)",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(vii)",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title7-vol4/pdf/CFR-2025-title7-vol4-sec273-2.pdf#page=28",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title7-vol4/pdf/CFR-2025-title7-vol4-sec273-2.pdf#page=29",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov
        programs = p.usda.snap.categorical_eligibility
        pa_tanf_authorized = False
        if "tanf" in programs and not p.hhs.tanf.abolish_tanf:
            # An open TANF case can confer eligibility below the payment floor.
            pa_tanf_authorized = spm_unit("is_tanf_enrolled", period) & spm_unit(
                "pa_tanf_eligible", period
            )
        spm_level_programs = [program for program in programs if program != "ssi"]
        person = spm_unit.members
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # 7 CFR 273.2(j)(2)(ix): ineligible noncitizens and students and residents of an
        # institution aren't members here. Somebody else has to be left. The paragraph
        # names people who fail the work requirements of § 273.7 too. They still count
        # here, because leaving them out must not raise the others' benefit
        # (§ 273.11(c)(1)(ii)(D)).
        not_member = person("is_snap_nonhousehold_member", period) | ~person(
            "is_snap_immigration_status_eligible", period
        )
        all_members_receive_ssi = spm_unit.any(~not_member) & spm_unit.all(
            receives_ssi | not_member
        )
        # 7 CFR 273.2(j)(2)(i)(A) and (E): a household is categorically eligible
        # when "all members" receive cash assistance or SSI. TANF is modeled for
        # the whole SPM unit except in Kansas, Arkansas, from October 2015 Oklahoma
        # and from July 2021 Idaho. Arkansas TEA counts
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
        # IDAPA 16.03.04.178 asks for TAFI, AABD or SSI for everybody. Beside a paid TAFI
        # grant, somebody outside the TAFI family may have AABD or SSI. If not, noncash
        # aid or the ordinary tests decide. Section .179 names an ineligible legal
        # noncitizen, not an undocumented relative. A student whom SNAP leaves out isn't
        # tested, because 7 CFR 273.11(d) leaves out the student's money too. Neither is a
        # resident of an institution (7 CFR 273.2(j)(2)(ix)(D)).
        outside_tafi = (
            outside_paid_tafi_family(person, period, parameters) & ~receives_ssi
        )
        if outside_tafi.any():
            status = person("immigration_status", period.this_year)
            undocumented = status == status.possible_values.UNDOCUMENTED
            tested = (
                outside_tafi
                & ~undocumented
                & ~left_out_as_student(person, period)
                & ~person("is_snap_institution_resident", period)
            )
            without_cash = without_cash | spm_unit.any(tested)
        # KEESM 2510(1): a paid or reported Kansas grant covers only its
        # monthly assistance unit. 7 CFR 273.2(j)(2)(ix) leaves ineligible
        # noncitizens, ineligible students and people who fail the work
        # requirements of § 273.7 out of the household, and § 273.24(b)
        # leaves out people past the time limit. KEESM 2143.4 leaves
        # noncitizens without documents out of the non-financial tests.
        kansas = spm_unit.household("state_code", period.this_year) == StateCode.KS
        if kansas.any():
            member = person("ks_tanf_is_monthly_assistance_unit_member", period)
            without_cash = without_cash | (
                kansas
                & spm_unit.any(
                    ~member & ~receives_ssi & ~person("is_snap_excluded_member", period)
                )
            )
        # Oklahoma identifies adults outside the grant from October 2015.
        # Only SNAP members without SSI break the all-members cash test.
        if period.start >= (2015, 10, 1):
            oklahoma = spm_unit.household("state_code_str", period) == "OK"
            if oklahoma.any():
                outside_ok = (
                    person("ok_tanf_adult_outside_case", period)
                    & ~person("ok_tanf_is_assistance_unit_member", period)
                    & ~person("is_snap_excluded_member", period)
                    & ~receives_ssi
                )
                without_cash = without_cash | (oklahoma & spm_unit.any(outside_ok))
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
            all_members_receive_ssi
            | (receives_tanf_cash & ~without_cash)
            | ne_withheld
            | pa_tanf_authorized
        )
        for program in spm_level_programs:
            receives = add(spm_unit, period, [program]) > 0
            if program == "is_tanf_non_cash_eligible":
                # Once one home enters this month, Core stores false for the
                # others. A home whose grant doesn't cover everybody keeps its
                # calculated answer. Any other home keeps the stored one.
                entered = reported(spm_unit, program, period)
                blank = without_cash & receives_tanf_cash & ~entered
                tests = (
                    meets_tanf_non_cash_gross_income_test,
                    meets_tanf_non_cash_net_income_test,
                    meets_tanf_non_cash_asset_test,
                )
                if blank.any() and (
                    entered.any()
                    or any(
                        has_input_for_period(spm_unit.simulation, test.__name__, period)
                        for test in tests
                    )
                ):
                    calculated = np.ones(spm_unit.count, dtype=bool)
                    for test in tests:
                        name = test.__name__
                        missing = blank & ~reported(spm_unit, name, period)
                        answer = spm_unit(name, period)
                        if missing.any():
                            answer = where(
                                missing,
                                test.formula(spm_unit, period, parameters),
                                answer,
                            )
                        calculated &= answer
                    receives = where(blank, calculated, receives)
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
