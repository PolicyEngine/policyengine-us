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
            original = add(person, period, p.agi_subtractions)
            if period.start.year < 2021:
                return original

            # Match loss_ald_person, including capital losses offsetting gains.
            tax_unit = person.tax_unit
            capital_part = max_(
                0,
                tax_unit("loss_ald", period)
                - tax_unit("limited_business_loss", period),
            )
            share = filer_share(person, period, person("capital_losses", period))
            gains = person("capital_gains", period)
            allowed_loss = capital_part * share
            status = tax_unit("filing_status", period)
            # Unspecified adjustments may change the interest in Ohio AGI.
            affected = (
                (status == status.possible_values.JOINT)
                & ~person("is_tax_unit_dependent", period)
                & (-gains > allowed_loss)
                & (person("oh_other_additions", period) == 0)
                & (person("oh_other_subtractions", period) == 0)
            )
            ohio_interest = max_(
                0,
                person("taxable_interest_income", period)
                - person("us_govt_interest_person", period),
            )
            corrected = 0
            for source in p.agi_subtractions:
                if source == "capital_gains":
                    corrected = corrected - allowed_loss
                elif source == "interest_income":
                    corrected = corrected + ohio_interest
                else:
                    corrected = corrected + person(source, period)
            return where(affected, corrected, original)
        # A reform repealed the loss deduction, so AGI includes each of these
        # amounts with no loss taken off (irs_gross_income).
        included = 0
        for source in p.agi_subtractions:
            included = included + max_(0, person(source, period))
        return included
