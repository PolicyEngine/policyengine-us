from policyengine_us.model_api import *


class mt_tanf_immigration_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Montana TANF based on immigration status"
    definition_period = MONTH
    reference = "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF301.2.pdf#page=9"
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        gov = parameters(period).gov
        p = gov.states.mt.dhs.tanf
        immigration_status = person("immigration_status", period.this_year)
        immigration_status_str = immigration_status.decode_to_str()
        has_qualifying_status = np.isin(
            immigration_status_str,
            p.qualified_noncitizen_status,
        )
        is_citizen = immigration_status == immigration_status.possible_values.CITIZEN

        is_subject_to_bar = np.isin(immigration_status_str, p.five_year_bar_statuses)
        years_in_qualified_status = person("years_since_us_entry", period.this_year)
        past_bar = years_in_qualified_status >= gov.hhs.tanf.five_year_bar_years

        return is_citizen | (has_qualifying_status & (~is_subject_to_bar | past_bar))
