from policyengine_us.model_api import *


class mn_mfip_rent_subsidy_unclear(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nothing shows whether MFIP counts a Minnesota family's rent subsidy"
    documentation = (
        "The family has or may have a rent subsidy (mn_mfip_has_rent_subsidy), and "
        "nothing says whether it is exempt from the $50 rule. A certified "
        "incapacity that severely limits a caregiver's work exempts it, and so does "
        "a caregiver who is needed at home, and most entries can't show that. The "
        "family keeps the regular SNAP calculation and its whole MFIP cash, and gets "
        "no housing assistance grant. Enter "
        "mn_mfip_reported_rent_subsidy_exemption. If the family has no rent "
        "subsidy, enter takes_up_housing_assistance_if_eligible as false."
    )
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6"
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        subsidized = spm_unit("mn_mfip_has_rent_subsidy", period)
        exempt = spm_unit("mn_mfip_rent_subsidy_exempt", period)
        reported = spm_unit("mn_mfip_reported_rent_subsidy_exemption", period)
        not_stated = reported == reported.possible_values.NOT_STATED
        return subsidized & ~exempt & not_stated
