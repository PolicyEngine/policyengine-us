from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.mi_ccap_star_rating import (
    MICCAPStarRating,
)
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.mi_ccap_provider_type import (
    MICCAPProviderType,
)


def _scheduled_contribution(spm_unit, period, parameters):
    # RFT 270 p.3: the per-child amount and the family limit for the month's
    # income and family size.
    p = parameters(period).gov.states.mi.mdhhs.ccap
    fc = p.family_contribution
    countable_income = spm_unit("mi_ccap_countable_income", period)
    size = spm_unit("mi_ccap_program_group_size", period)

    # Look up the income band index (0-6) from the per-size scale.
    bands = p.income.scale.band_thresholds
    band = select(
        [
            size == 1,
            size == 2,
            size == 3,
            size == 4,
            size == 5,
            size == 6,
            size == 7,
            size == 8,
            size == 9,
        ],
        [
            bands.size_1.calc(countable_income),
            bands.size_2.calc(countable_income),
            bands.size_3.calc(countable_income),
            bands.size_4.calc(countable_income),
            bands.size_5.calc(countable_income),
            bands.size_6.calc(countable_income),
            bands.size_7.calc(countable_income),
            bands.size_8.calc(countable_income),
            bands.size_9.calc(countable_income),
        ],
        default=bands.size_10.calc(countable_income),
    )
    # The family contribution is waived entirely for income-waived groups.
    income_waived = spm_unit("mi_ccap_income_waived", period)
    per_child_fc = where(income_waived, 0, fc.per_child[band])
    family_limit = where(income_waived, 0, fc.family_limit[band])
    return per_child_fc, family_limit


def _months_since_determination(spm_unit, period):
    # Consecutive enrolled months form one stretch of eligibility. It starts in
    # the application month when that month is reported as not yet enrolled and
    # the family was eligible in it, and otherwise in the first enrolled month.
    months = np.zeros(spm_unit.count, dtype=int)
    continuing = spm_unit("mi_ccap_enrolled", period)
    month = period.last_month
    while continuing.any() and month.start.year >= FIRST_MODELED_YEAR:
        enrolled = spm_unit("mi_ccap_enrolled", month)
        determined = enrolled
        if has_input_for_period(spm_unit.simulation, "mi_ccap_enrolled", month):
            determined = enrolled | spm_unit("mi_ccap_eligible", month)
        months += continuing & determined
        continuing = continuing & enrolled
        month = month.last_month
    # An approval runs through the same month of the next year, when the agency
    # redetermines the family (BAM 220 p.18, BAM 210 p.13). The next month is
    # the first under the new determination. We don't track the later
    # redetermination that adding a child allows (BAM 220 pp.17-19).
    return where(months > 0, (months - 1) % MONTHS_IN_YEAR + 1, 0)


class mi_ccap_family_contribution(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Michigan CDC family contribution per two-week pay period"
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/RF/Public/RFT/270.pdf#page=3",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/706.pdf#page=2",
        # PDF pages 1-2, 10-11, 16-19
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BAM/220.pdf#page=1",
        # PDF pages 13, 21
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BAM/210.pdf#page=13",
        "https://www.law.cornell.edu/cfr/text/45/98.21#a_3",
    )

    def formula(spm_unit, period, parameters):
        # RFT 270 / BEM 706: the family contribution is a flat dollar amount
        # per child per two-week pay period, based on the family income band,
        # and capped at a per-family limit. It is waived for income-waived
        # children and for income-eligible children at a 3 Star (or higher)
        # provider.
        per_child_fc, family_limit = _scheduled_contribution(
            spm_unit, period, parameters
        )

        # BAM 220 pp.1-2: between determinations, a change in circumstances can
        # lower the contribution but cannot raise it, except through a provider
        # change (the star waiver below). BAM 210 p.21: temporary excess income
        # approved at redetermination sets the highest level, which is where
        # the schedule puts income above the exit limit.
        months = _months_since_determination(spm_unit, period)
        for offset in range(1, MONTHS_IN_YEAR + 1):
            carried = months >= offset
            if not carried.any():
                break
            prior_per_child_fc, prior_family_limit = _scheduled_contribution(
                spm_unit, period.offset(-offset), parameters
            )
            per_child_fc = where(
                carried, min_(per_child_fc, prior_per_child_fc), per_child_fc
            )
            family_limit = where(
                carried, min_(family_limit, prior_family_limit), family_limit
            )

        # BEM 706 / RFT 270 p.3: the contribution is also waived per child when
        # the child attends a licensed provider (center or family/group home) at
        # the star waiver threshold or higher. License-exempt providers have no
        # Great Start to Quality rating, so their income-eligible children
        # always pay regardless of any star rating on the record.
        fc = parameters(period).gov.states.mi.mdhhs.ccap.family_contribution
        person = spm_unit.members
        is_eligible_child = person("mi_ccap_eligible_child", period)
        provider_type = person("mi_ccap_provider_type", period)
        is_licensed = provider_type != MICCAPProviderType.LICENSE_EXEMPT
        star_rating = person("mi_ccap_star_rating", period)
        star_level = select(
            [
                star_rating == MICCAPStarRating.STAR_1,
                star_rating == MICCAPStarRating.STAR_2,
                star_rating == MICCAPStarRating.STAR_3,
                star_rating == MICCAPStarRating.STAR_4,
                star_rating == MICCAPStarRating.STAR_5,
            ],
            [1, 2, 3, 4, 5],
        )
        star_waived = is_licensed & (star_level >= fc.star_waiver_threshold)
        child_pays = is_eligible_child & ~star_waived
        num_paying_children = spm_unit.sum(child_pays)
        return min_(per_child_fc * num_paying_children, family_limit)
