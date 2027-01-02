from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class la_fitap_grant_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Louisiana FITAP family whose grant isn't paid"
    documentation = (
        "Whether the family is eligible for FITAP and takes it up, but its grant is "
        "below the $10 minimum. Entries of is_tanf_enrolled and then of "
        "takes_up_tanf_if_eligible decide whether it gets aid. Without them an "
        "entered payment of $0 means that it doesn't. A larger grant counts as not "
        "paid, because it is recouped or pending, when the family enters that it is "
        "enrolled and was paid $0, and the grant surely covers everybody at home."
    )
    definition_period = MONTH
    defined_for = "la_fitap_eligible"
    # B-641-1-FITAP: the unit is eligible, but no grant is paid.
    reference = "https://public.powerdms.com/LADCFS/documents/398921"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        amounts = ("tanf", "tanf_if_takes_up")
        ended = parameters(year).gov.hhs.tanf.abolish_tanf or _payment_decides(
            spm_unit, year, (), parameters, (*amounts, "la_fitap")
        )
        if ended:
            return spm_unit.filled_array(False, dtype=bool)
        # What is said about enrollment decides, then what is said about take-up.
        # Without either, an entered payment of $0 means no aid.
        # tanf_if_takes_up is only the amount that taking it up would bring.
        says_enrolled = reported(spm_unit, "is_tanf_enrolled", period)
        enrolled = spm_unit("is_tanf_enrolled", period)
        says_takes_up = reported(spm_unit, "takes_up_tanf_if_eligible", year)
        paid = reported(spm_unit, "la_fitap", period) | reported(spm_unit, "tanf", year)
        takes_up = spm_unit("takes_up_tanf_if_eligible", year) & (says_takes_up | ~paid)
        gets_fitap = where(says_enrolled, enrolled, takes_up)
        below_minimum = gets_fitap & (spm_unit("la_fitap", period) == 0)
        # A larger grant isn't paid while it is recouped or its first payment is
        # pending. An enrolled family shows that with an entered payment of $0.
        entered_zero = reported(spm_unit, "tanf", year) & (spm_unit("tanf", year) == 0)
        unpaid = says_enrolled & enrolled & entered_zero
        if unpaid.any():
            unpaid &= _everybody_is_in_the_grant(spm_unit, period, parameters)
        return below_minimum | unpaid


def _everybody_is_in_the_grant(spm_unit, period, parameters):
    """Whether the entries leave no doubt that the grant covers the whole home.

    That is so with one adult, with a married couple, and where every adult is
    named as a child's parent or married to one (LAC 67:III.1203, C-120-FITAP).
    Somebody of 18 counts as an adult unless entered as in secondary school.
    """
    person = spm_unit.members
    year = period.this_year
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", year)
    child = person("age", year) < where(student, limit.student, limit.non_student)
    spouse = person("ssi_co_resident_spouse_index", year)
    unit = spm_unit.members_entity_id
    married = ~child & (spouse >= 0) & ~child[spouse] & (unit[spouse] == unit)
    parent = linked_child_count(person, year, child) > 0
    parent |= married & parent[spouse]
    adults = spm_unit.sum(~child)
    one_family = (
        (adults <= 1)
        | ((adults == 2) & (spm_unit.sum(married) == 2))
        | spm_unit.all(child | parent)
    )
    # Ineligible noncitizens and foster children aren't in the grant.
    eligible = person("is_citizen_or_legal_immigrant", year) & ~person(
        "is_in_foster_care", period
    )
    return one_family & spm_unit.all(eligible)
