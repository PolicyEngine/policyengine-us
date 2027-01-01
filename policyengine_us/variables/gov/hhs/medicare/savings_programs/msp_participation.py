from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.is_209b_ssi_recipient_for_medicaid import (
    meets_209b_medicaid_criteria,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def ssi_brings_medicaid(person, year, parameters, *, before_medicaid=False):
    """Whether SSI brings buy-in, subject to receipt in the current month."""
    classified = person("medicaid_ssi_recipient_state_classification", year)
    states = classified.possible_values
    applies = person("takes_up_medicaid_if_eligible", year)
    if has_input_for_period(person.simulation, "medicaid_enrolled", year):
        # Core stores false for a person without an entry once another has one.
        entered = reported(person, "medicaid_enrolled", year)
        applies = where(
            entered | ~np.any(entered), person("medicaid_enrolled", year), applies
        )
    state = person.household("state_code_str", year)
    categories = parameters(year).gov.hhs.medicaid.eligibility.categories
    is_covered = categories.ssi_recipient.is_covered[state].astype(bool)
    covered = is_covered & (classified == states.SSI_CRITERIA)
    # Section 209(b) spenddown depends on the premium before the state
    # determines Medicaid. Only use that determination for final payments.
    if not before_medicaid and np.any(classified == states.SECTION_209B):
        # The annual recipient flag reads December's reported SSI. Here the
        # caller checks receipt in the month for which the premium is due.
        if has_input_for_period(
            person.simulation, "is_209b_ssi_recipient_for_medicaid", year
        ):
            covered = covered | person("is_209b_ssi_recipient_for_medicaid", year)
        else:
            covered = covered | meets_209b_medicaid_criteria(person, year, parameters)
    return (is_covered & (classified == states.SECTION_1634)) | (covered & applies)


class msp_participation(Variable):
    value_type = bool
    entity = Person
    label = "Medicare Savings Program participation for an eligible person"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.909#p-435.909(b)",
        # PDF pages 20-21,34
        "https://www.cms.gov/files/document/chapter-1-program-overview-and-policy.pdf#page=20",
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_8",
    )
    documentation = (
        "Participation gate, separate from financial and Medicare eligibility. "
        "A person participates by taking up the program, or without applying "
        "in a month when SSI brings Medicaid. Section 1634 states enroll SSI "
        "recipients in Medicaid automatically, and SSI-criteria states need a "
        "Medicaid application. Section 209(b) states apply their own criteria "
        "to SSI recipients. Those who meet them and enroll also participate. "
        "Qualified Medicare Beneficiary status starts the "
        "month after it is determined (42 U.S.C. 1396a(e)(8)); the model "
        "starts it in the same month."
    )

    def formula(person, period, parameters):
        takes_up = person("takes_up_msp_if_eligible", period.this_year)
        # Apply the SSI route to the recipient and month, not their unit or
        # every month in a year with some SSI receipt.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        return takes_up | (
            receives_ssi & ssi_brings_medicaid(person, period.this_year, parameters)
        )
