from policyengine_us.model_api import *


class msp_participation(Variable):
    value_type = bool
    entity = Person
    label = "Medicare Savings Program participation for an eligible person"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.909#p-435.909(b)",
        # PDF pages 20-21
        "https://www.cms.gov/files/document/chapter-1-program-overview-and-policy.pdf#page=20",
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_8",
    )
    documentation = (
        "Participation gate, separate from financial and Medicare eligibility. "
        "A person participates by taking up the program, or without applying "
        "in a month when SSI brings Medicaid. Section 1634 states enroll SSI "
        "recipients in Medicaid automatically, and SSI-criteria states need a "
        "Medicaid application. Section 209(b) states apply their own criteria "
        "to SSI recipients, so SSI alone is not participation there; "
        "medicaid_part_b_buy_in_premium_coverage pays the Part B premium of "
        "those who qualify. Qualified Medicare Beneficiary status starts the "
        "month after it is determined (42 U.S.C. 1396a(e)(8)); the model "
        "starts it in the same month."
    )

    def formula(person, period, parameters):
        takes_up = person("takes_up_msp_if_eligible", period.this_year)
        # Apply the SSI route to the recipient and month, not their unit or
        # every month in a year with some SSI receipt.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        classified = person(
            "medicaid_ssi_recipient_state_classification", period.this_year
        )
        classifications = classified.possible_values
        applies_for_medicaid = person("takes_up_medicaid_if_eligible", period.this_year)
        ssi_brings_medicaid = (classified == classifications.SECTION_1634) | (
            (classified == classifications.SSI_CRITERIA) & applies_for_medicaid
        )
        return takes_up | (receives_ssi & ssi_brings_medicaid)
