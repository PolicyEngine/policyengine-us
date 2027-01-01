from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._military_pension import (
    counted_military_pension,
)
from policyengine_us.variables.gov.states.nm.hca.nm_works.income.nm_works_gross_income import (
    is_clear_member,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def no_parental_support(person, period, cash):
    # A military pension that counts in the case is support too.
    pension = counted_military_pension(person, period)
    if np.any(pension > 0):
        pension = where(is_clear_member(person, period.this_year), pension, 0)
    return (
        (person("nm_works_earned_income_person", period) == 0)
        & (person("tanf_gross_unearned_income", period) == 0)
        & (pension == 0)
        & (cash == 0)
        & (person.spm_unit("nm_works_available_real_estate_equity", period) == 0)
    )


def only_child_at_home(person, period):
    """An adult's count identifies the other resident only in a shared pair."""
    home = person.household.reference_entity.members_entity_id
    unit = person.spm_unit
    pair = (
        (person.household.nb_persons() == 2)
        & (unit.nb_persons() == 2)
        & (unit.min(home) == unit.max(home))
    )
    adult_parent = (person("age_in_month", period) >= 18) & (
        person("own_children_in_household", period.this_year) == 1
    )
    status = person("immigration_status", period.this_year)
    undocumented = status == status.possible_values.UNDOCUMENTED
    # A count alone cannot settle attribution under 8.102.520.13.
    if np.any(pair & adult_parent & undocumented):
        cash = add(
            person,
            period.this_year,
            ["bank_account_assets", "stock_assets", "bond_assets"],
        )
        supported = undocumented & ~no_parental_support(person, period, cash)
        pair &= ~unit.any(adult_parent & supported)
    return pair & ~adult_parent & unit.any(adult_parent)


def linked_or_proxy_caretaker(person, period):
    year = period.this_year
    first_parent, second_parent = co_resident_parent_indices(person, year)
    has_parent = (first_parent >= 0) | (second_parent >= 0)

    # Require a co-resident filer in the child's SPM unit.
    minor = person("age_in_month", period) < 18
    adult_filer = person("is_tax_unit_head_or_spouse", year) & ~minor
    related_dependent = person("is_tax_unit_dependent", year) & person(
        "is_related_to_head_or_spouse", year
    )
    # A teenager with a job can file a return and still live with a parent.
    minor_filer = minor & person("is_tax_unit_head", year)
    proxy = (related_dependent | minor_filer) & person.spm_unit.any(adult_filer)
    return has_parent | proxy


class nm_works_has_qualifying_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Child lives with a qualifying New Mexico Works caretaker"
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"
    documentation = (
        "Whether the child lives with a qualifying parent, guardian or relative. "
        "From July 2024, a sole adult reporting one child can identify the "
        "other resident across returns. Absent a link, a related dependent with "
        "an adult tax-unit head or spouse in the same SPM unit is a proxy. So is a "
        "minor living there who heads their own return. "
        "Set this directly for other qualifying caretakers or to correct the proxy."
    )

    def formula(person, period):
        return linked_or_proxy_caretaker(person, period)

    def formula_2024_07_01(person, period):
        caretaker = linked_or_proxy_caretaker(person, period)
        # 8.102.400.12(A)(2) NMAC. Enter a documented exemption directly.
        minor = person("age_in_month", period) < 18
        married = person.family("is_married", period.this_year) | (
            person.marital_unit.nb_persons() == 2
        )
        minors_alone = (person.household.nb_persons() == 2) & person.household.all(
            minor & ~married
        )
        return (caretaker | only_child_at_home(person, period)) & ~minors_alone
