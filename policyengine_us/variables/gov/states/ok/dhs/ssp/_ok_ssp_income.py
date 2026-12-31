from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed._need_based_aid import (
    receives_need_based_aid,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


def ok_ssp_income(person, period, parameters, *, combined):
    p = parameters(period).gov.states.ok.dhs.ssp
    ssi = parameters(period).gov.ssa.ssi
    # 317:35-5-42(i) rounds each monthly source before applying exclusions.
    # NOTE: 317:35-5-42(b)(9)(A) counts wages "before deductions, such as
    # ... cafeteria plans are subtracted", so pre-tax health premiums stay in
    # the state's wage count. Federal SSI excludes them (POMS SI 00820.102),
    # and the ssi term below keeps that treatment.
    earned = 0
    for source in ssi.income.sources.earned:
        earned = earned + np.floor(max_(person(source, period), 0) + 0.5)
    unearned = 0
    for source in ssi.income.sources.unearned:
        if source not in p.excluded_unearned_sources:
            unearned = unearned + np.floor(max_(person(source, period), 0) + 0.5)
    # 317:35-5-42(f)(11) excludes one-third of a minor child's child support.
    child = person("is_child", period.this_year)
    unearned = max_(
        unearned
        - child
        * np.floor(max_(person("child_support_received", period), 0) + 0.5)
        * ssi.income.exclusions.child_support_share,
        0,
    )
    # The deemed parental income allocates only for children younger than 18
    # (OAC 340:15-1-2, 340:15-1-6(b)(1)).
    unearned = unearned + person(
        "ok_ssp_unearned_income_deemed_from_ineligible_parent", period
    )
    # Appendix C-1, Schedule VIII.E sets monthly and yearly student limits.
    earned = max_(
        earned
        - person("ssi_blind_or_disabled_working_student_exclusion_monthly", period)
        - person("is_blind", period.this_year) * p.blind_earned_exclusion,
        0,
    )
    benefit = person("ssi", period)
    # VTR shelter is counted separately, without the $20 income exclusion.
    arrangement = person("ssi_federal_living_arrangement", period)
    vtr = arrangement == arrangement.possible_values.ANOTHER_PERSONS_HOUSEHOLD
    joint = person("ssi_couple_computation_applies", period)
    shelter = (
        vtr
        * where(joint, ssi.amount.couple / 2, ssi.amount.individual)
        * ssi.amount.one_third_reduction_rate
    )
    # ssi_pmv_amount gives each member of an SSI couple the whole couple
    # presumed maximum value, which federal SSI counts once per couple.
    # NOTE: federal SSI also runs a couple computation for an aged, blind or
    # disabled spouse who is not eligible (issue 10243), so the half equals the
    # deeming value (1/6 couple FBR + $10) even when 317:35-5-42(m)(4) deems
    # nothing and the individual value would apply.
    ism = person("ssi_in_kind_support_and_maintenance_monthly", period)
    ism = where(joint, ism / 2, ism)
    if combined:
        eligible = person("ok_ssp_eligible", period)
        # 317:35-5-42(l)(2) excludes an ineligible spouse's need-based aid and
        # all income that the aid's own test considered. This text took effect
        # on September 12, 2022; the model starts with the first full month.
        if (period.start.year, period.start.month) >= (2022, 10):
            aided = ~eligible & receives_need_based_aid(person, period)
            earned = where(aided, 0, earned)
            unearned = where(aided, 0, unearned)
        # 317:35-5-42(l)(12) excludes an ineligible spouse's in-kind support
        # and maintenance.
        unearned = unearned + ism * eligible
        allocation = ~eligible * person("ok_ssp_spouse_child_allocation", period)
        earned = max_(earned - max_(allocation - unearned, 0), 0)
        unearned = max_(unearned - allocation, 0)
        earned = _ssi_couple_total(person, period.this_year, earned)
        unearned = _ssi_couple_total(person, period.this_year, unearned)
        # Exclude the spouse's SSI separately from the aid exclusion above.
        benefit = _ssi_couple_total(person, period.this_year, benefit * eligible)
        # 317:35-5-42(b)(8)(A) counts the one-third value once, for the
        # individual or the eligible couple, never for an ineligible spouse.
        shelter = _ssi_couple_total(person, period.this_year, shelter * eligible)
    else:
        unearned = unearned + ism
    countable = (
        _apply_ssi_exclusions(
            earned * MONTHS_IN_YEAR, unearned * MONTHS_IN_YEAR, parameters, period
        )
        / MONTHS_IN_YEAR
    )
    # SSI is needs-based income and does not consume the general exclusion.
    return countable + benefit + shelter
