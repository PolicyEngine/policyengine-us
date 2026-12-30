from policyengine_core.errors import ParameterNotFoundError
from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


class ut_fep_all_adults_in_case(Variable):
    value_type = bool
    entity = SPMUnit
    label = "All adults appear to belong to the Utah FEP case"
    documentation = (
        "Calculated result, not an input. The family can deduct support only "
        "when the adult relationships indicate one case and nobody gets SSI."
    )
    definition_period = YEAR
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211"
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov.states.ut.dwf.fep.eligibility
        age = person("age", period)
        child = (age < p.child_age_limit) | (
            (age < p.student_age_limit) & person("is_in_secondary_school", period)
        )
        adult = ~child
        count = spm_unit.sum(adult)
        couple = (count == 2) & spm_unit.any(
            adult & (person.marital_unit.sum(adult) == 2)
        )

        # A reported child could be the younger adult. In that case require
        # a link from a child, as in Montana's TANF parent test.
        youngest = person.spm_unit.min(where(adult, age, np.inf))
        parent = adult & is_parent_of_child_in_spm_unit(person, period, child)
        parent = parent & (
            (age - youngest < 12) | (linked_child_count(person, period, child) > 0)
        )
        parents_and_spouses = ~spm_unit.any(adult & ~person.marital_unit.any(parent))

        months = period.get_subperiods(MONTH)
        reported = spm_unit.any(person("receives_ssi", period, options=[ADD]) > 0)
        take_up = person("takes_up_ssi_if_eligible", period)
        calculated = False
        try:
            for month in months:
                paid = person("ssi", month) > 0
                entitled = person("ssi_if_takes_up", month) > 0
                calculated = calculated | spm_unit.any(paid | (entitled & take_up))
        except ParameterNotFoundError:
            # Some historical FEP years predate the SSI parameters.
            calculated = False
        return ((count == 1) | couple | parents_and_spouses) & ~(reported | calculated)
