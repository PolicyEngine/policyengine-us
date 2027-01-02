from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    person_schedule_d_gains,
)


def _exclusions_are_known(person, period):
    """Joint filers from 2021, whose excluded income in Ohio AGI is worked out."""
    if period.start.year < 2021:
        return np.zeros(person.count, dtype=bool)
    status = person.tax_unit("filing_status", period)
    return (status == status.possible_values.JOINT) & ~person(
        "is_tax_unit_dependent", period
    )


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
        deduct_losses = above_the_line(parameters, period, ["loss_ald"])
        known = _exclusions_are_known(person, period)
        if period.start.year >= 2021:
            ohio_interest = max_(
                0,
                person("taxable_interest_income", period)
                - person("us_govt_interest_person", period),
            )
            # Only federally exempt interest can enter through an addition.
            # Treasury interest already subtracted cannot absorb it.
            additions = max_(0, person("oh_other_additions", period))
            ohio_interest = ohio_interest + min_(
                additions, max_(person("tax_exempt_interest_income", period), 0)
            )

        if deduct_losses and period.start.year >= 2021:
            # Match loss_ald_person, including capital losses offsetting gains.
            tax_unit = person.tax_unit
            capital_part = max_(
                0,
                tax_unit("loss_ald", period)
                - tax_unit("limited_business_loss", period),
            )
            share = filer_share(person, period, person("capital_losses", period))
            allowed_loss = capital_part * share
            business_part = max_(0, person("loss_ald_person", period) - allowed_loss)
            rent = person("rental_income", period)
            farm_rent = person("farm_rent_income", period)

        included = 0
        for source in p.agi_subtractions:
            amount = (
                person_schedule_d_gains(person, period)
                if source == "capital_gains"
                else person(source, period)
            )
            # Without loss_ald, gross income includes only positive amounts.
            if not deduct_losses:
                amount = max_(0, amount)
            if period.start.year >= 2021:
                if source == "interest_income":
                    amount = where(known, ohio_interest, amount)
                elif source == "estate_royalty_income":
                    # Royalties classify part of estate income already in AGI.
                    estate = max_(0, person("estate_income", period))
                    amount = where(known, min_(max_(0, amount), estate), 0)
                elif source == "non_sch_d_capital_gains":
                    amount = where(known, max_(0, amount), 0)
                elif deduct_losses and source == "capital_gains":
                    amount = where(known, max_(amount, 0) - allowed_loss, amount)
                elif deduct_losses and source == "rental_income":
                    # Section 461(l) can limit the loss included in AGI.
                    net_rent = max_(rent, 0) - min_(max_(-rent, 0), business_part)
                    amount = where(known, net_rent, amount)
                elif deduct_losses and source == "farm_rent_income":
                    # Other rental losses use the deductible loss first.
                    left = max_(business_part - max_(-rent, 0), 0)
                    farm_loss = min_(max_(-farm_rent, 0), left)
                    amount = where(known, max_(farm_rent, 0) - farm_loss, amount)
            included = included + amount
        return included
