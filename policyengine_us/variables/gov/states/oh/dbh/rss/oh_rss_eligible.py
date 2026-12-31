from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_reached,
)
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    supplement_medicaid_enrolled,
)


class oh_rss_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Ohio RSS categorical and placement requirements"
    definition_period = MONTH
    defined_for = StateCode.OH
    documentation = (
        "From August 1, 2016, enter a Chapter 5160:1-3 determination as "
        "oh_rss_medicaid_eligible. Earlier months use Medicaid enrollment. "
        "An applicant who meets SSI's criteria other than income can also meet "
        "the Medicaid requirement through Ohio's state-supplement-only group."
    )
    reference = (
        "https://web.archive.org/web/20160904235325/http://codes.ohio.gov:80/oac/5160:1-5-01v1",
        "https://web.archive.org/web/20180922102707id_/http://codes.ohio.gov:80/oac/5160:1-5-01",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/1/5/5160$1-5-01_20201214.pdf#page=2",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/1/5/5160$1-5-01_20231201.pdf#page=2",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/1/5/5160$1-5-01_20250801.pdf#page=2",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5122-36-02",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502005001",
        # PDF pages 17-18
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/OH/OH-15-015.pdf#page=17",
    )

    def formula(person, period, parameters):
        return _meets_rss_requirements(person, period, parameters, use_enrollment=True)

    # Paragraph (C) of 5160:1-5-01 requires a determination in the August
    # 2016, June 2018 and December 2020 editions. A blank is an estimate.
    def formula_2016_08_01(person, period, parameters):
        return _meets_rss_requirements(person, period, parameters, use_enrollment=False)


def _meets_rss_requirements(person, period, parameters, use_enrollment):
    p = parameters(period).gov.states.oh.dbh.rss
    # 5160:1-5-01(C)(1)(a) requires eligibility for medical assistance.
    # PolicyEngine's Ohio aged, blind or disabled Medicaid income limit is
    # the SSI benefit rate (5160:1-3-03.5(B)(3)). Ohio's state plan also
    # covers, under 42 CFR 435.232, people who receive only a state
    # supplement and "would be eligible for SSI except for the level of
    # their income", including aged, blind and disabled individuals in
    # group living arrangements (SPA 15-015, Attachment 2.2-A, pages
    # 15-16). RSS pays the difference between countable income and its
    # income standard in cash, so a candidate who meets SSI's other
    # criteria but whose income is too high for SSI meets the condition.
    state_supplement_only = person("is_ssi_eligible", period) & (
        person("uncapped_ssi", period) < 0
    )
    # Rule 5160:1-5-01 counts SSI as income ((E)(4)(a)) and does not
    # require or bar its receipt, and a section 1619(a) recipient is
    # treated as receiving SSI for Medicaid (42 U.S.C. 1382h(a)(1)), so
    # that group qualifies like any other SSI recipient. POMS SI 02302.010
    # B.2.b lists Ohio among the States that do not supplement 1619(a)
    # payments; the model follows the Ohio rules (candidate
    # us:ssi-state-supplement-section-1619a-recipients).
    candidate = (
        person("oh_rss_certified", period)
        & (person("age_in_month", period) >= p.minimum_age)
        & person("is_ssi_aged_blind_disabled", period.this_year)
        & ssi_age_reached(person, period, parameters)
    )
    needs_medicaid = candidate & ~state_supplement_only
    if not np.any(needs_medicaid):
        return candidate
    if use_enrollment:
        ordinary = supplement_medicaid_enrolled(person, period, needs_medicaid, "OH")
    else:
        ordinary = needs_medicaid & person("oh_rss_medicaid_eligible", period)
    return (candidate & state_supplement_only) | ordinary
