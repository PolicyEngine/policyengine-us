from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.co.ccap.co_ccap_parameter_instant import (
    co_ccap_parameter_instant,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class co_ccap_child_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Child eligibility for Colorado Child Care Assistance Program"
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=17",
        # 8 CCR 1403-1 3.103(Z), (MM), 3.111(F) and 3.114(B)(1), PDF pages 6, 8, 34-35, 61
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=6",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=8",
        "https://spl.cde.state.co.us/artemis/huserials/hu62510internet/hu62510202527internet.pdf#page=23",
        # Pub. L. 118-42, div. G, section 209(f)(3)
        "https://www.govinfo.gov/content/pkg/PLAW-118publ42/html/PLAW-118publ42.htm",
        # 8 CCR 1403-1 3.111(B)(1), PDF page 31
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=31",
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
        age = person("age_in_month", period)
        age_eligible = age < age_limit
        custody = person("co_ccap_child_custody_status", period)
        in_custody = where(
            custody == custody.possible_values.UNSPECIFIED,
            person("is_tax_unit_dependent", period.this_year),
            custody == custody.possible_values.IN_CUSTODY,
        )
        # The shared CCDF test reads the federal list as of January 1. A status that
        # joins the list during the year counts from the next month on, such as
        # Compact of Free Association residents from March 9, 2024.
        listed_now = parameters(period).gov.dhs.immigration.qualified_noncitizen_status
        listed_in_january = parameters(
            period.this_year
        ).gov.dhs.immigration.qualified_noncitizen_status
        status = person("immigration_status", period.this_year).decode_to_str()
        newly_listed = np.isin(status, listed_now) & ~np.isin(status, listed_in_january)
        status_eligible = where(
            parameters(period).gov.states.co.ccap.child_status_test_in_effect,
            person("is_ccdf_immigration_eligible_child", period.this_year)
            | newly_listed
            | person("co_ccap_child_has_qualified_noncitizen_status", period.this_year),
            True,
        )
        spm_unit = person.spm_unit.reference_entity
        authorized = person("co_ccap_child_has_authorized_care", period)
        has_authorization = spm_unit.any(authorized)
        entry_flag = "co_ccap_is_in_entry_process"
        entry = spm_unit(entry_flag, period)
        if has_input_for_period(person.simulation, entry_flag, period):
            # Core stores true for a family without an entry once another family
            # has one. An authorization still selects continuation there.
            entered = reported(spm_unit, entry_flag, period)
            entry = where(entered, entry, ~has_authorization)
        redetermination = spm_unit("co_ccap_is_in_re_determination_process", period)
        ongoing = spm_unit.project(~(entry | redetermination) & has_authorization)
        # Age-outs wait until redetermination, and the county checks citizenship or
        # legal residence at a review. An authorization can override
        # inferred dependency, but custody still applies on the days of care.
        continuing = authorized & (custody != custody.possible_values.NOT_IN_CUSTODY)
        # The county tests the caretakers' activity at application and
        # redetermination, for each child it authorizes (3.111(B)(1), 3.132(A)).
        activity = person("co_ccap_child_activity_eligible", period)
        review = spm_unit.project(entry | redetermination)
        eligible = age_eligible & in_custody & status_eligible & (~review | activity)
        return where(ongoing, continuing, eligible)
