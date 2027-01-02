from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.ccap.eligibility.ak_ccap_family_member import (
    ccap_family,
    minor_at_certification,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)

# Manual §§4080-2 H.6 and I include professional practices, farms and K-1 income.
OTHER_BUSINESSES = (
    "sstb_self_employment_income",
    "farm_operations_income",
    "partnership_income",
    "s_corp_income",
)


def _raises_child(person, year):
    """Include parents, their spouses and filers raising an unlinked child."""
    child = person("is_child", year)
    first, second = co_resident_parent_indices(person, year)
    no_resident_parent = child & (first < 0) & (second < 0)
    own = person("own_children_in_household", year)
    linked = linked_child_count(person, year)
    # Manual §4070-4 A.1 excludes extended family. An adult child can
    # account for a filer's entire positive count. Zero can mean unknown.
    accounted_for = (own > 0) & (own <= linked)
    parent = ~child & (
        (linked_child_count(person, year, child) > 0)
        | (own > linked)
        | (
            person("is_tax_unit_head_or_spouse", year)
            & ~accounted_for
            & person.tax_unit.any(no_resident_parent)
        )
    )
    return parent | (~child & person.marital_unit.any(parent))


class ak_ccap_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alaska CCAP countable earned income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=907",
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=203",
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=222",
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=223",
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=226",
    )

    def formula(spm_unit, period, parameters):
        # Manual §4080-2 J.4 prorates annual self-employment income over
        # 12 months when self-employment income exceeds 185% of the federal
        # poverty guideline for the family size, and over the "months of
        # normal season of work" otherwise. We don't model the seasonal
        # branch at the moment because PolicyEngine treats
        # `self_employment_income` as annualized; the standard period
        # conversion from annual to monthly approximates the >185% FPG
        # branch.
        p_income = parameters(period).gov.states.ak.dpa.ccap.income.countable_income
        adult_age = parameters(period).gov.states.ak.dpa.ccap.age_threshold.adult
        person = spm_unit.members
        is_adult = person("age", period.this_year) >= adult_age
        earned_per_person = add(person, period, p_income.earned_sources)
        # The January 2023 manual (§4080-2 J) bars losses across businesses.
        if period.start.year >= 2023:
            # A combined K-1 entry without its two parts is one business.
            split = (person("partnership_income", period) != 0) | (
                person("s_corp_income", period) != 0
            )
            combined = where(split, 0, person("partnership_s_corp_income", period))
            profit = max_(combined, 0)
            for source in OTHER_BUSINESSES:
                profit = profit + max_(person(source, period), 0)
            raises_child = _raises_child(person, period.this_year)
            earned_per_person = earned_per_person + where(raises_child, profit, 0)
        member = person("ak_ccap_family_member", period)
        # Manual §4220 excludes children's earnings until renewal.
        settled, parents, _ = ccap_family(person, period, parameters)
        if np.any(settled):
            child = (
                settled & ~parents & minor_at_certification(person, period, parameters)
            )
            is_adult = is_adult & ~child
        return spm_unit.sum(earned_per_person * (is_adult & member))
