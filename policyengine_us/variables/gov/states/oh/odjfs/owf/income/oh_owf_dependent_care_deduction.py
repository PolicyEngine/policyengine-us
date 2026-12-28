from policyengine_us.model_api import *


class oh_owf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio OWF dependent care deduction"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = (
        # Filed May 4, 2010
        "https://www.registerofohio.state.oh.us/pdfs/5101/1/23/5101$1-23-20_PH_OF_N_RU_20100504_1130.pdf#page=9",
        # May 2017 revision, PDF pages 10-11
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5101/1/23/5101$1-23-20_20170501.pdf#page=10",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20",
    )
    documentation = (
        "The deduction uses the amounts the assistance group paid from private funds."
    )

    def formula(spm_unit, period, parameters):
        # Both inputs hold what this assistance group paid, so the group that
        # paid for the care gets the deduction.
        child_care = spm_unit("oh_owf_verified_private_child_care", period)
        adult_care = spm_unit("oh_owf_verified_private_adult_care", period)
        # The incapacitated adult must live in the home but may be outside the
        # assistance group.
        person = spm_unit.members
        incapacitated_adult = person("is_adult", period.this_year) & person(
            "is_incapable_of_self_care", period.this_year
        )
        adult_in_home = spm_unit.any(person.household.any(incapacitated_adult))
        return max_(child_care, 0) + max_(adult_care, 0) * adult_in_home
