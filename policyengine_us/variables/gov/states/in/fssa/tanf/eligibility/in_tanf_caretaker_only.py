from importlib import import_module

from policyengine_us.model_api import *

five_year_barred = import_module(
    "policyengine_us.variables.gov.states.in.fssa.tanf.eligibility.in_tanf_is_participating_member"
).five_year_barred


class in_tanf_caretaker_only(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Indiana TANF caretaker qualifies alone through a child on SSI"
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/dfr/files/2400.pdf#page=29"

    def formula_2010_07(spm_unit, period, parameters):
        # FSSA 2414.05.00: SSI alone can exclude the last eligible child
        # without disqualifying the caretaker.
        person = spm_unit.members
        year = period.this_year
        limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", year)
        child = person("age", year) < where(student, limits.student, limits.non_student)
        participating = person("in_tanf_is_participating_member", period)
        on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        eligible_child = (
            child
            & person("is_citizen_or_legal_immigrant", year)
            & ~five_year_barred(person, period, parameters)
        )
        return (
            spm_unit.any(eligible_child & on_ssi)
            & ~spm_unit.any(child & participating)
            & spm_unit.any(~child & participating)
        )
