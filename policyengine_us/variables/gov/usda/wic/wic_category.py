from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


def wic_pregnancy_month(person, period, *, history=False):
    """Count the end month for income eligibility, but not the pregnant package."""
    end = person("ri_pregnancy_end_date", period.this_year)
    dated = end != np.datetime64("1970-01-01")
    month = np.datetime64(period.start.date).astype("datetime64[M]")
    months_since = (month - end.astype("datetime64[M]")).astype(int)
    available = (
        period.start.year - FIRST_MODELED_YEAR
    ) * MONTHS_IN_YEAR + period.start.month
    # Identical entries are indistinguishable from a carried month. Count
    # forward from the first one, including runs that started last year.
    term = 9
    lookback = MONTHS_IN_YEAR if history else 0
    repeats = last_positive = 0
    previous = np.zeros_like(months_since)
    for offset in range(min(available - 1, lookback + term), -1, -1):
        entry = person("current_pregnancy_month", period.offset(-offset, "month"))
        repeats = where(entry == previous, repeats + 1, 0)
        previous = entry
        if offset <= lookback:
            # A distinct month above nine is itself positive. Its copies
            # measure elapsed time from that entry, just like copies of nine.
            elapsed = offset + max_(0, min_(entry, term) + repeats - term)
            last_positive = where(entry > 0, elapsed, last_positive)
    positive = (previous > 0) & (last_positive == 0)
    if not history:
        return positive & (~dated | (months_since <= 0))

    inferred = ~dated & ~positive & (last_positive > 0)
    pregnant = positive & (~dated | (months_since < 0))
    return pregnant, dated, where(inferred, last_positive, months_since), inferred


class WICCategory(Enum):
    PREGNANT = "Pregnant"
    POSTPARTUM = "Postpartum"
    BREASTFEEDING = "Breastfeeding"
    INFANT = "Infant"
    CHILD = "Child"
    NONE = "None"


class wic_category(Variable):
    value_type = Enum
    entity = Person
    definition_period = MONTH
    possible_values = WICCategory
    default_value = WICCategory.NONE
    documentation = (
        "Demographic category for the Special Supplemental Nutrition Program for "
        "Women, Infants and Children (WIC). Repeated pregnancy months count "
        "forward through month nine. A new number above nine counts for "
        "that month only. Without a date, the six months after "
        "the last pregnancy month are postpartum. A date in ri_pregnancy_end_date takes "
        "precedence from the month the pregnancy ended and makes a "
        "woman in any state postpartum from the month in which the pregnancy ended "
        "through the sixth month after it, and not later, with or without an infant "
        "at home. The yes-or-no entry under_60_days_postpartum doesn't say when the "
        "pregnancy ended. Beside a foster infant under six months and without a date "
        "or entered months, "
        "it stands for a pregnancy that ended at the turn of the year, so it counts "
        "from January to June. With a date, it counts only in the months before the "
        "pregnancy ended."
    )
    label = "WIC demographic category"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1786#b",
        "https://www.ecfr.gov/current/title-7/part-246/section-246.2",
        "https://www.ecfr.gov/current/title-7/section-246.7#p-246.7(g)(1)(ii)",
        # WIC Policy Memorandum 96-1: states may certify a woman who
        # breastfeeds an infant she did not give birth to.
        "https://www.fna.usda.gov/wic/non-birth-mothers-certified-breastfeeding-women",
        # Oregon's definition includes foster parents.
        "https://www.oregon.gov/oha/PH/HEALTHYPEOPLEFAMILIES/WIC/Documents/ppm/710.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.wic
        year = period.this_year
        pregnant = person("is_pregnant", year)
        mother = person("is_mother", year)
        breastfeeding = person("is_breastfeeding", year)
        age = person("age", year)
        tax_unit = person.tax_unit
        family = person.family
        # Postpartum status depends on the woman's own pregnancy (7 CFR
        # 246.2). A woman may breastfeed an infant she did not give birth to.
        # Without parent-child links, match each infant to at most one woman.
        infant = age < p.age_limit.infant
        # A foster infant does not show that the caregiver was recently
        # pregnant, so leave foster infants out of the postpartum match. Keep
        # them when a mother in the family is herself in foster care; as the
        # youngest mother, she is matched first. A foster infant still counts
        # for a woman who breastfeeds.
        foster_child = person("is_in_foster_care", period)
        foster_mother = family.any(foster_child & mother)
        under_six_months = age < p.postpartum_period / MONTHS_IN_YEAR
        young_infant = under_six_months & (~foster_child | foster_mother)
        in_motherless_tax_unit = ~tax_unit.any(mother)

        # 1. A woman reported as breastfeeding is feeding an infant, so match
        # her first: to an infant in her tax unit, else to any remaining infant
        # in her family (youngest breastfeeding women first).
        bf_rank_tax_unit = person.get_rank(tax_unit, age, breastfeeding)
        bf_in_tax_unit = breastfeeding & (bf_rank_tax_unit < tax_unit.sum(infant))
        bf_rest = breastfeeding & ~bf_in_tax_unit
        bf_rank_family = person.get_rank(family, age, bf_rest)
        family_infants_left = family.sum(infant) - family.sum(bf_in_tax_unit)
        bf_in_family = bf_rest & (bf_rank_family < family_infants_left)
        breastfeeding_woman = bf_in_tax_unit | bf_in_family

        # Take the matched infants out of the pools, oldest first, so that
        # breastfeeding women count against infants aged six months to one
        # year before younger ones (inputs cannot tell which infant is whose:
        # a breastfeeding woman and another mother in one tax unit are assumed
        # to have the older and the younger infant). Family matches take
        # infants from tax units without a mother first.
        infant_rank_tax_unit = person.get_rank(tax_unit, -age, infant)
        taken = infant & (infant_rank_tax_unit < tax_unit.sum(bf_in_tax_unit))
        left = infant & ~taken
        infant_rank_family = person.get_rank(
            family, where(in_motherless_tax_unit, 0, 2) - age, left
        )
        taken = taken | (left & (infant_rank_family < family.sum(bf_in_family)))
        free_young_infant = young_infant & ~taken

        # 2. Match each remaining infant under six months to one other mother
        # in its tax unit, youngest first, and an infant in a tax unit without
        # a mother to one of the family's remaining mothers.
        candidate = mother & ~breastfeeding_woman
        pp_rank_tax_unit = person.get_rank(tax_unit, age, candidate)
        pp_in_tax_unit = candidate & (
            pp_rank_tax_unit < tax_unit.sum(free_young_infant)
        )
        pp_rest = candidate & ~pp_in_tax_unit
        pp_rank_family = person.get_rank(family, age, pp_rest)
        pp_in_family = pp_rest & (
            pp_rank_family < family.sum(free_young_infant & in_motherless_tax_unit)
        )
        postpartum = pp_in_tax_unit | pp_in_family

        monthly_pregnant, entered, months_since, inferred = wic_pregnancy_month(
            person, period, history=True
        )

        # A mother's own recent pregnancy establishes postpartum status
        # independently of which woman was matched to the foster infant. The
        # yes-or-no entry holds for the year. Without a date it stands for a
        # pregnancy that ended at the turn of the year, so it counts through June.
        foster_infant = under_six_months & foster_child
        postpartum = postpartum | (
            candidate
            & person("under_60_days_postpartum", year)
            & (entered | (period.start.month <= p.postpartum_period))
            & (tax_unit.any(foster_infant) | family.any(foster_infant))
        )

        # 3. From the month in which the pregnancy ended, an entered date decides
        # for her alone: postpartum through the sixth month after it (7 CFR
        # 246.7(g)(1)(ii)).
        postpartum = where(
            inferred | (entered & (months_since >= 0)),
            months_since <= p.postpartum_period,
            postpartum,
        )

        return select(
            [
                pregnant,
                breastfeeding_woman,
                monthly_pregnant,
                postpartum,
                infant,
                age < p.age_limit.child,
            ],
            [
                WICCategory.PREGNANT,
                WICCategory.BREASTFEEDING,
                WICCategory.PREGNANT,
                WICCategory.POSTPARTUM,
                WICCategory.INFANT,
                WICCategory.CHILD,
            ],
            default=WICCategory.NONE,
        )
