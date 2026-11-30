from importlib import import_module

from policyengine_us.model_api import *


rounded_or_tanf_grant = import_module(
    "policyengine_us.variables.gov.states.or.odhs.tanf.or_tanf"
).rounded_or_tanf_grant


class or_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oregon TANF eligible"
    documentation = (
        "Eligibility for regular monthly Oregon TANF cash benefits. The minimum "
        "grant is an eligibility condition beginning in July 2022."
    )
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-135-0070",
        # PDF pages 16-17 and 21-22
        "https://ch461rules.odhs.oregon.gov/historical/461-135-0070_history.pdf#page=16",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-165-0060",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        has_citizen = spm_unit.any(
            person("is_citizen_or_legal_immigrant", period.this_year)
        )
        income_eligible = spm_unit("or_tanf_income_eligible", period)
        resources_eligible = spm_unit("or_tanf_resources_eligible", period)
        return demographic_eligible & has_citizen & income_eligible & resources_eligible

    def formula_2022_07_01(spm_unit, period, parameters):
        # The July 2022 eligibility condition is in OAR 461-135-0070(1)(c).
        eligible = or_tanf_eligible.formula(spm_unit, period, parameters)
        p = parameters(period).gov.states["or"].odhs.tanf
        grant = rounded_or_tanf_grant(spm_unit, period)
        return eligible & (grant >= p.minimum_benefit)
