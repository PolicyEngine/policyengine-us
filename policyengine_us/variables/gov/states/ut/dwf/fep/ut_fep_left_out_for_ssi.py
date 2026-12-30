from policyengine_core.errors import ParameterNotFoundError
from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class ut_fep_left_out_for_ssi(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from Utah FEP size and income because of SSI"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R986-200-205",
        "https://rules.utah.gov/wp-content/uploads/uac04_04.pdf#page=143",
    )
    defined_for = StateCode.UT

    def formula_2008_01_01(person, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep.eligibility
        year = period.this_year
        age = person("age", year)
        child = (age < p.child_age_limit) | (
            (age < p.student_age_limit) & person("is_in_secondary_school", year)
        )
        # A child may also name a parent who files separately.
        family_member = person.tax_unit.any(child) | (
            linked_child_count(person, period, child) > 0
        )
        reported = person("receives_ssi", period)
        take_up = person("takes_up_ssi_if_eligible", year)
        try:
            paid = person("ssi", period) > 0
            entitled = person("ssi_if_takes_up", period) > 0
            calculated = paid | (entitled & take_up)
        except ParameterNotFoundError:
            # Some historical FEP years predate the SSI parameters.
            calculated = False
        return family_member & (reported | calculated)
