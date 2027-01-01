from policyengine_us.model_api import *


class ct_c4k_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Eligible child for Connecticut Care 4 Kids"
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-04/",
        "https://www.cga.ct.gov/2020/rpt/pdf/2020-R-0274.pdf#page=1",
        "https://www.ecfr.gov/current/title-45/section-98.21#p-98.21(a)(1)(ii)(F)",
        "https://www.govinfo.gov/content/pkg/FR-2016-09-30/pdf/2016-22986.pdf#page=1",
        "https://www.ctoec.org/forms-documents/12-month-eligibility-procedure.pdf#page=2",
    )

    def formula(person, period, parameters):
        return child_eligibility(person, period, parameters)


class ct_c4k_child_in_care(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Connecticut Care 4 Kids child eligibility with family overrides"
    reference = "https://www.ctoec.org/care-4-kids-regulations/#17b-749-04"

    def formula(person, period, parameters):
        name = "ct_c4k_eligible_child"
        eligible = person(name, period)
        simulation = person.simulation
        if not has_input_for_period(simulation, name, period):
            return eligible

        # Core fills an input array with False for people without entries.
        # Keep each reporting family's decisions, including explicit denials.
        situation = (
            simulation.situation_input
            or getattr(simulation, "_ltss_builder_input", None)
            or {}
        )
        people = situation.get("people", {})
        month = str(period)
        entered = np.zeros(person.count, dtype=bool)
        for index, key in enumerate(person.ids):
            value = people.get(key, {}).get(name)
            entered[index] = (
                month in value if isinstance(value, dict) else value is not None
            )
        if not np.any(entered):
            return eligible
        return where(
            person.spm_unit.any(entered),
            eligible,
            child_eligibility(person, period, parameters),
        )


def child_eligibility(person, period, parameters):
    p = parameters(period).gov.states.ct.oec.c4k.age_threshold
    age = person("age", period.this_year)
    is_disabled = person("is_disabled", period.this_year)
    age_limit = where(is_disabled, p.special_needs_child, p.child)
    age_eligible = age < age_limit
    is_dependent = person("is_tax_unit_dependent", period.this_year)
    immigration_eligible = person(
        "is_ccdf_immigration_eligible_child", period.this_year
    )
    full_availability = person("ct_c4k_has_available_second_parent", period)
    available_hours = person("ct_c4k_second_parent_available_hours_per_week", period)
    requested_hours = person("childcare_hours_per_week", period.this_year)
    # Without requested hours, available hours can't show that all are covered.
    covers_all_hours = full_availability | (
        (requested_hours > 0) & (available_hours >= requested_hours)
    )
    preserve_care = person("ct_c4k_preserve_certified_care", period)
    # Connecticut protected any age change during certification from
    # April 1, 2016 (C4K-POL-16-02 p. 2, see also 45 CFR 98.21(a)(1)(ii)(F)).
    if period.start.date >= date(2016, 4, 1):
        age_eligible = age_eligible | (preserve_care & (age == age_limit))
    second_parent_blocks_care = covers_all_hours & ~preserve_care
    return (
        age_eligible & is_dependent & immigration_eligible & ~second_parent_blocks_care
    )
