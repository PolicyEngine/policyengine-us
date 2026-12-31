from policyengine_us.model_api import *


class in_eap_possible_exchange_student(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Can be a foreign exchange student for Indiana EAP"
    defined_for = StateCode.IN
    reference = (
        # Section 3.3 (page 25).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2026.pdf#page=25",
        # Section 3.3 (page 23).
        "https://www.in.gov/ihcda/files/Indiana%20LIHEAP%20Intake%20and%20Operations%20Program%20Manual%20PY2027%20Final2.pdf#page=23",
    )

    def formula(person, period, parameters):
        # Without a stated type, use the Section 3.3 approximation below. A
        # student who is neither a citizen nor a qualified noncitizen can be one, or can
        # be a relative or a roommate.
        noncitizen = ~person("is_citizen_or_legal_immigrant", period)
        secondary = person("is_in_secondary_school", period)
        # A full-time college student who is a dependent looks like a relative. A bill for
        # heat or electricity settles nothing: Section 3.3 has no exception for it.
        college = person("is_full_time_college_student", period) & ~person(
            "is_tax_unit_dependent", period
        )
        # With anyone but other such students in the SPM unit, the student looks like a
        # relative too.
        resident = person("in_eap_resident_type", period)
        types = resident.possible_values
        inferred = person.spm_unit.all(noncitizen & (secondary | college))
        return where(
            resident == types.NOT_STATED, inferred, resident == types.EXCHANGE_STUDENT
        )
