from policyengine_us.model_api import *


class oh_joint_filing_credit_agi_subtractions(Variable):
    value_type = float
    entity = Person
    label = "Ohio qualifying income for the joint filing credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-5747.055",
        "https://tax.ohio.gov/static/forms/ohio_individual/individual/2021/pit-it1040-booklet.pdf#page=20",
    )
    defined_for = StateCode.OH

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.tax.income.credits.joint_filing
        if above_the_line(parameters, period, ["loss_ald"]):
            return add(person, period, p.agi_subtractions)
        # A reform repealed the loss deduction, so AGI includes each of these
        # amounts with no loss taken off (irs_gross_income).
        included = 0
        for source in p.agi_subtractions:
            included = included + max_(0, person(source, period))
        return included
