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
        # Section 3.3 leaves out foreign exchange students, and no input names one. A
        # student who is neither a citizen nor a qualified noncitizen can be one, or can
        # be a relative or a roommate.
        noncitizen = ~person("is_citizen_or_legal_immigrant", period)
        secondary = person("is_in_secondary_school", period)
        # A full-time college student can be one only when alone in the SPM unit, not a
        # dependent and without a bill for heat or electricity.
        spm_unit = person.spm_unit
        bills = spm_unit("heating_expense", period) + spm_unit(
            "pre_subsidy_electricity_expense", period
        )
        college = (
            person("is_full_time_college_student", period)
            & (spm_unit.nb_persons() == 1)
            & ~person("is_tax_unit_dependent", period)
            & (bills == 0)
        )
        # If other people share the SPM unit, the student looks like a relative.
        return spm_unit.all(noncitizen & (secondary | college))
