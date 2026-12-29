from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_family_resources_eligible import (
    family_heads,
)


class nd_tanf_standard_of_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Dakota TANF standard of need"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_05.htm",
        # N.D.A.C. 75-02-01.2-37, PDF pages 29-30
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=29",
    )
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nd.dhs.tanf.benefit
        person = spm_unit.members

        # SSI recipients may not be included in the household, nor a child who
        # isn't deprived when another child is. A stepparent without an eligible
        # child of their own isn't an eligible caretaker, nor is an adult outside the
        # household.
        included = ~(
            person("nd_tanf_receives_ssi", period)
            | person("nd_tanf_is_left_out_child", period)
            | person("nd_tanf_is_stepparent", period)
            | person("nd_tanf_is_outside_household", period)
            | person("nd_tanf_family_resources_ineligible", period)
        )

        # Caretakers: head or spouse of tax unit, or a minor parent without an adult
        is_caretaker = person("nd_tanf_is_caretaker", period)
        # A minor who isn't known to have approval to live without an adult
        # counts as a child.
        unapproved = person("nd_tanf_is_unapproved_minor_caretaker", period)
        caretaker_count = spm_unit.sum(is_caretaker & ~unapproved & included)

        # Children: dependents who meet TANF demographic eligibility
        is_dependent = person("is_tax_unit_dependent", period)
        is_tanf_eligible = person("is_person_demographic_tanf_eligible", period)
        is_child = is_dependent & is_tanf_eligible & (~is_caretaker | unapproved)
        child_count = spm_unit.sum(is_child & included)

        # Cap to match 400-19-110-05 table structure (0-2 caretakers, 0-10 children)
        caretaker_count_capped = min_(caretaker_count, 2).astype(int)
        child_count_capped = min_(child_count, p.max_children).astype(int)

        combined = p.standard_of_need[caretaker_count_capped][child_count_capped]
        # Section 63(6) budgets each independent family separately.
        head = family_heads(person, period.this_year)
        split = spm_unit.sum(head) > 1
        if not np.any(split):
            return combined
        tax = person.tax_unit
        adults = min_(tax.sum(is_caretaker & ~unapproved & included), 2).astype(int)
        children = min_(tax.sum(is_child & included), p.max_children).astype(int)
        standard = p.standard_of_need[adults][children]
        passes = head & ~person("nd_tanf_family_resources_ineligible", period)
        return where(split, spm_unit.sum(where(passes, standard, 0)), combined)
