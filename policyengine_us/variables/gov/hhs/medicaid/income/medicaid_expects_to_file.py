from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.tools.state_eitc_helpers import eitc_filing_status_eligible
from policyengine_us.variables.gov.irs.credits.earned_income.eitc import (
    election_earnings,
)
from policyengine_us.variables.gov.irs.tax_unit_is_filer import files_a_return
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class medicaid_expects_to_file(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Expects to file a federal tax return for Medicaid household rules"
    documentation = (
        "From January 2014, 42 CFR 435.603(a)(2) and (f) make the expected "
        "return relevant to household composition. Entering false cannot "
        "undo a return the model says the tax unit files. A household that "
        "loses the earned income credit solely because a state entry shows "
        "part-time attendance still counts as expecting to file."
    )
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)"

    def formula(tax_unit, period, parameters):
        return tax_unit("tax_unit_is_filer", period)

    def formula_2014(tax_unit, period, parameters):
        expects = tax_unit("tax_unit_is_filer", period) | tax_unit(
            "medicaid_applicant_expects_to_file", period
        )
        # One unit's entry leaves false for the others, which isn't their answer.
        # Who files can't be worked out before the first modeled year.
        blank = ~reported(tax_unit, "tax_unit_is_filer", period)
        modeled = period.start.year >= FIRST_MODELED_YEAR
        if modeled and blank.any() and not blank.all():
            expects |= blank & files_a_return(tax_unit, period)
        person = tax_unit.members
        # The child test that ignores state entries about part-time school.
        child = person("is_irs_qualifying_child", period)
        lost_child = child & ~person("is_eitc_qualifying_child", period)
        if not lost_child.any() or has_input_for_period(
            tax_unit.simulation, "is_eitc_qualifying_child", period
        ):
            return expects

        # A return's own entry about filing or the credit stands.
        answered = np.any(
            [
                reported(tax_unit, name, period)
                for name in (
                    "tax_unit_is_filer",
                    "eligible_for_refundable_credits",
                    "eitc",
                )
            ],
            axis=0,
        )
        earnings = tax_unit("eitc_earned_income", period)
        election_year = parameters(period).gov.irs.credits.eitc.election_year
        if election_year:
            # Earnings of 2019 can replace those of 2020 and 2021.
            earnings = max_(
                earnings,
                election_earnings(tax_unit, period, election_year, parameters),
            )

        # Below the filing threshold the EITC income ceiling does not bind.
        would_claim = tax_unit.any(
            lost_child & person("eitc_identification_accepted", period)
        )
        return expects | (
            ~answered
            & would_claim
            & (earnings > 0)
            & tax_unit("eitc_investment_income_eligible", period)
            & tax_unit("filer_meets_eitc_identification_requirements", period)
            & eitc_filing_status_eligible(
                tax_unit, period, parameters, qualifying_child=child
            )
            & tax_unit("filer_can_be_refunded_restricted_credits", period)
            & tax_unit("takes_up_eitc", period)
            & tax_unit("would_file_if_eligible_for_refundable_credit", period)
            & ~tax_unit(
                "head_or_spouse_is_qualifying_child_of_another_taxpayer", period
            )
        )
