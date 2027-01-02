from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states._ui_dependent_allowance import (
    parent_id_links,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)
from policyengine_us.variables.household.demographic.person._support_figures import (
    PAYMENTS,
    support_figures,
)


class ct_ui_shared_children(Variable):
    documentation = """
    Children either filer can count under § 31-234. A child designated
    to one filer stays with that filer. The head claims first, and only shared
    children pass to the spouse in paid weeks in which the head isn't paid.
    For shared and designated children the model interprets "mainly" as
    more than half. Section 31-234 does not resolve whether the largest
    contributor in a 40/35/25 split qualifies.

    A positive share_of_care_and_support_costs_paid_by_tax_filer for this
    year takes priority. Otherwise the latest year with a positive payment
    or cost supplies both figures, even if it is an earlier year. With
    positive costs, an entered zero payment excludes the child. A blank
    payment or missing costs leave dependency as the test for support.
    Update both amounts when support changes. For example, enter $8,400 paid towards
    $12,000 of costs for each child now supported at 70%.
    """

    value_type = int
    entity = Person
    label = "Connecticut UI children shared by the filers"
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-234"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance.dependents
        tax_unit = person.tax_unit
        head_or_spouse = person("is_tax_unit_head", period) | person(
            "is_tax_unit_spouse", period
        )
        age = person("age", period)
        # § 31-234 counts the claimant's "children or stepchildren", and
        # Vaccarella v. Fusari reads "children" to include those to whom the
        # claimant stands in loco parentis, whatever their parent ids name.
        in_loco_parentis_id = person("ct_ui_in_loco_parentis_claimant_id", period)
        person_id = person("person_id", period)
        names_filer, names_others = parent_id_links(person, period)
        # With one id or none, no parent shared with a filer and no parent who
        # is another tax-unit member, a dependent younger than the older filer
        # and not marked as a filer's parent or grandparent stands in for a
        # child.
        filer_age = tax_unit.max(where(head_or_spouse, age, 0))
        unlinked_child = (
            ~names_others
            & (age < filer_age)
            & ~person("is_parent_of_filer_or_spouse", period)
            & ~person("is_grandparent_of_filer_or_spouse", period)
        )
        is_dependent = person("is_tax_unit_dependent", period)
        age_eligible = child_age_eligible(person, period, p)
        # A designation that names the head or spouse takes the child out of
        # the shared count and, if the child qualifies, credits it to that
        # person alone, so the other spouse never counts it. A designation
        # that names anyone else credits no one and leaves the child to the
        # parent ids.
        designation_names_filer = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(tax_unit):
            safe = np.maximum(member, 0)
            designation_names_filer |= (
                (member >= 0)
                & (in_loco_parentis_id == person_id[safe])
                & head_or_spouse[safe]
            )
        claimant_child = (
            is_dependent & (names_filer | unlinked_child) & ~designation_names_filer
        )
        return tax_unit.sum(claimant_child & age_eligible)


def child_age_eligible(person, period, p):
    """Test age, full-time study or disability, and the claimant's support."""
    age = person("age", period)
    disabled = person("is_disabled", period)
    student = person("is_full_time_student", period)
    return (
        (age < p.age_limit.child) | ((age < p.age_limit.student) & student) | disabled
    ) & ~mainly_supported_elsewhere(person, period)


def mainly_supported_elsewhere(person, period):
    """Use the recorded share or costs, without estimating missing costs."""
    share = person(
        "effective_share_of_care_and_support_costs_paid_by_tax_filer", period
    )
    _, costs, sources = support_figures(person, period)
    payment_entered = np.zeros(person.count, dtype=bool)
    simulation = person.simulation
    entries = simulation.get_holder(PAYMENTS).get_input_periods(
        branch_name=simulation.branch_name
    )
    for year, from_year in sources:
        # Support figures group annual and multi-year entries by start date.
        # Check the original period to distinguish a reported zero from a blank.
        for entry in entries:
            if entry.unit == YEAR and entry.start == year.start:
                payment_entered |= from_year & reported(person, PAYMENTS, entry)
    known_support = (share > 0) | ((costs > 0) & payment_entered)
    return known_support & (share <= 0.5)
