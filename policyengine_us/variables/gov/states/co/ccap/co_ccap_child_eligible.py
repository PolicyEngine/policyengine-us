from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.entry.co_ccap_is_in_entry_process import (
    co_ccap_review_flags,
)
from policyengine_us.variables.gov.states.co.ccap.co_ccap_parameter_instant import (
    co_ccap_parameter_instant,
)


class co_ccap_child_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Child eligibility for Colorado Child Care Assistance Program"
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=17",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=35",
        "https://spl.cde.state.co.us/artemis/huserials/hu62510internet/hu62510202527internet.pdf#page=23",
    )
    definition_period = MONTH
    defined_for = StateCode.CO

    def formula(person, period, parameters):
        instant_str = co_ccap_parameter_instant(period)
        p = parameters(instant_str).gov.states.co.ccap
        # Section 3.111(F) extends the age limit for verified care needs or
        # court supervision. The model uses disability as a proxy for care needs.
        disabled = person("is_disabled", period.this_year)
        court_supervision = person("is_under_court_supervision", period.this_year)
        age_limit = where(
            disabled | court_supervision, p.disabled_age_limit, p.age_limit
        )
        age_eligible = person("age", period.this_year) < age_limit
        custody = person("co_ccap_child_custody_status", period)
        in_custody = where(
            custody == custody.possible_values.UNSPECIFIED,
            person("is_tax_unit_dependent", period.this_year),
            custody == custody.possible_values.IN_CUSTODY,
        )
        spm_unit = person.spm_unit.reference_entity
        authorized = person("co_ccap_child_has_authorized_care", period)
        has_authorization = spm_unit.any(authorized)
        entry, redetermination = co_ccap_review_flags(
            spm_unit, period, has_authorization
        )
        ongoing = spm_unit.project(~(entry | redetermination) & has_authorization)
        # Counties check age-outs at redetermination. The model uses the
        # supplied annual age at application or review.
        return where(ongoing, authorized, age_eligible & in_custody)
