from policyengine_us.model_api import *


class oh_rss_medicaid_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Ohio RSS Medicaid determination under Chapter 5160:1-3"
    definition_period = MONTH
    defined_for = StateCode.OH
    documentation = (
        "Enter the applicant's monthly Chapter 5160:1-3 determination for RSS. "
        "Supply all people for each entered month. Otherwise the model assumes "
        "an application and estimates eligibility through SSI or aged, blind "
        "or disabled Medicaid, independently of coverage take-up."
    )
    reference = (
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/1/5/5160$1-5-01_20201214.pdf#page=2",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/1/5/5160$1-5-01_20231201.pdf#page=2",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/1/5/5160$1-5-01_20250801.pdf#page=2",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-3-02.4",
    )

    def formula_2020_12_14(person, period, parameters):
        year = period.this_year
        # Test the ABD pathways directly. An expansion category can take
        # precedence in medicaid_category even when ABD also applies.
        abd = person("is_ssi_recipient_for_medicaid", year) | person(
            "is_optional_senior_or_disabled_for_medicaid", year
        )
        return abd & person("is_medicaid_immigration_status_eligible", year)
