from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.is_optional_senior_or_disabled_asset_eligible import (
    _optional_asset_eligible,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.is_optional_senior_or_disabled_for_medicaid import (
    _optional_senior_or_disabled,
)


class oh_rss_medicaid_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Ohio RSS Medicaid decision (blank means estimated, not denied)"
    definition_period = MONTH
    defined_for = StateCode.OH
    documentation = (
        "If no decision is entered for the month, the model assumes the person "
        "applied and estimates Ohio's Chapter 5160:1-3 decision from age, "
        "blindness or disability, income, savings and immigration status. "
        "A blank is an estimate, not a denial. Enter false for each month "
        "the state did not find the applicant eligible. If you enter a decision "
        "for anyone, supply one for everyone that month because omitted people "
        "default to false. Setting medicaid_enrolled or "
        "takes_up_medicaid_if_eligible to false indicates lack of coverage "
        "and does not establish a denial. RSS uses this decision from August 1, 2016."
        " The separate state-supplement-only Medicaid pathway is tested independently."
    )
    reference = (
        "https://web.archive.org/web/20160904235325/http://codes.ohio.gov:80/oac/5160:1-5-01v1",
        "https://web.archive.org/web/20180922102707id_/http://codes.ohio.gov:80/oac/5160:1-5-01",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/1/5/5160$1-5-01_20201214.pdf#page=2",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/1/5/5160$1-5-01_20231201.pdf#page=2",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/1/5/5160$1-5-01_20250801.pdf#page=2",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-3-02.4",
    )

    # The August 2016 rule requires a determination even without enrollment.
    def formula_2016_08_01(person, period, parameters):
        # OAC 5160:1-3-02.4(B)(4) and 5160:1-3-05.1(B)(8), (C)(1)
        # allow equality from August, before the next annual calculation.
        year = period.this_year
        assets = _optional_asset_eligible(person, year, parameters, limit_month=period)
        optional = _optional_senior_or_disabled(person, year, parameters, assets)
        abd = person("is_ssi_recipient_for_medicaid", year) | optional
        return abd & person("is_medicaid_immigration_status_eligible", year)

    def formula_2017_01_01(person, period, parameters):
        year = period.this_year
        # Test the ABD pathways directly. An expansion category can take
        # precedence in medicaid_category even when ABD also applies.
        abd = person("is_ssi_recipient_for_medicaid", year) | person(
            "is_optional_senior_or_disabled_for_medicaid", year
        )
        return abd & person("is_medicaid_immigration_status_eligible", year)
