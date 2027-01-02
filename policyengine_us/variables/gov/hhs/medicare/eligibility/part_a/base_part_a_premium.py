from policyengine_us.model_api import *


class base_part_a_premium(Variable):
    value_type = float
    entity = Person
    label = "Medicare Part A Base Premium"
    unit = USD
    documentation = (
        "Annual Medicare Part A premium. Most people (99%) qualify for "
        "premium-free Part A with 40+ quarters of Medicare-covered employment. "
        "Those with 30-39 quarters, or whose spouse has 30-39, pay a reduced "
        "premium, and others with fewer than 30 quarters pay the full premium."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1395i-2#d_4",
        "https://www.cms.gov/newsroom/fact-sheets/2025-medicare-parts-b-premiums-and-deductibles",
    )
    defined_for = "is_medicare_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicare.part_a
        quarters_covered = person("medicare_quarters_of_coverage", period)

        premium_free_part_a = person("is_premium_free_part_a", period)
        # 42 U.S.C. 1395i-2(d)(4)(B): own quarters (i), or those of a husband or
        # wife (ii), wherever they live. Two adults whom the model pairs by age
        # alone can be relatives or partners, so they don't count. The entries
        # don't show the year of marriage that (ii) asks for. The default of 40
        # stands for "not entered", so a spouse with 40 quarters changes nothing
        # here. A spouse with that many can also make Part A free, which this
        # formula doesn't decide.
        marital_unit = person.marital_unit
        married = (marital_unit.nb_persons() == 2) & ~marital_unit(
            "is_couple_inferred_from_ages", period
        )
        spouse_quarters = marital_unit.sum(quarters_covered) - quarters_covered
        spouse_reduces_premium = (
            married
            & (spouse_quarters >= p.reduced_premium_quarters_threshold)
            & (spouse_quarters < p.premium_free_quarters_threshold)
        )
        pays_reduced_premium = (
            quarters_covered >= p.reduced_premium_quarters_threshold
        ) | spouse_reduces_premium
        premium_amount = where(
            pays_reduced_premium,
            p.reduced_premium,
            p.full_premium,
        )
        return where(premium_free_part_a, 0, premium_amount) * MONTHS_IN_YEAR
