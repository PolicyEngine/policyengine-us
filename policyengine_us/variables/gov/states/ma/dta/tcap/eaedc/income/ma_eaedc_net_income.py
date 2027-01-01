from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    counted_people,
    unearned_and_deemed_income,
)


class ma_eaedc_net_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC net income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-335",
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=56",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/Financial_Req/Inc_Deemed.htm",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        counted = counted_people(person, period)
        separate = person("ma_eaedc_separate_applicant", period)
        other_income = unearned_and_deemed_income(
            spm_unit, period, parameters, counted, separate
        )
        earned = spm_unit("ma_eaedc_countable_earned_income", period)
        return earned + other_income
