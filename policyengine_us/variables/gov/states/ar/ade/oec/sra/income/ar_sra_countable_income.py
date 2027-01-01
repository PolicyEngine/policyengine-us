from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)

# FSU §4.3.6 includes Schedule C practices, farms and K-1 businesses.
OTHER_BUSINESSES = (
    "sstb_self_employment_income",
    "farm_operations_income",
    "partnership_s_corp_income",
)


def _raises_child(person, period):
    """Return parents and spouses, and whether care identifies a resident parent."""
    year = period.this_year
    minor = person("is_child", year)
    # FSU §4.1 asks for the parents of the children who need the care.
    child = person("is_ar_sra_age_eligible", period) & (
        person("childcare_attending_days_per_month", year) > 0
    )
    first, second = co_resident_parent_indices(person, year)
    unlinked_child = child & (first < 0) & (second < 0)
    custodian = person("is_tax_unit_head_or_spouse", year) & person.tax_unit.any(
        unlinked_child
    )
    # Parent IDs explain some of a person's own children, such as a grown daughter.
    own_children = person("own_children_in_household", year)
    linked_parent = linked_child_count(person, year, child) > 0
    parent = ~minor & (
        linked_parent | (own_children > linked_child_count(person, year)) | custodian
    )
    return ~minor & person.marital_unit.any(parent), person.spm_unit.any(
        linked_parent & ~minor
    )


class ar_sra_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas SRA countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = (
        "https://dese.ade.arkansas.gov/Files/FSU-Procedural-Manual-June-2023_UPDATED_20230629075344.pdf#page=19",
        "https://dese.ade.arkansas.gov/Files/FSU-Procedural-Manual-June-2023_UPDATED_20230629075344.pdf#page=20",
        "https://dese.ade.arkansas.gov/Files/FSU-Procedural-Manual-June-2023_UPDATED_20230629075344.pdf#page=22",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ar.ade.oec.sra
        # FSU §4.3.2 excludes children's SSI and Social Security; mask by adult status.
        person = spm_unit.members
        is_adult = person("age", period.this_year) >= p.eligibility.adult_age_threshold
        if p.in_effect:
            raises_child, linked = _raises_child(person, period)
        per_person_income = 0
        for source in p.income.sources:
            income = person(source, period)
            # FSU §§4.1, 4.3.1. Keep the adult earnings fallback in units
            # without a resident parent identified by a child attending care.
            if p.in_effect and source in (
                "employment_income",
                "self_employment_income",
            ):
                income = where(linked & ~raises_child, 0, income)
            per_person_income = per_person_income + income
        if p.in_effect:
            for source in OTHER_BUSINESSES:
                # A loss in one source cannot offset another source's income.
                profit = max_(person(source, period), 0)
                per_person_income = per_person_income + where(raises_child, profit, 0)
        return spm_unit.sum(per_person_income * is_adult)
