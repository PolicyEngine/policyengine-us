from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.irs_gross_income import (
    own_gross_income,
)


class ctc_phase_in_relevant_earnings(Variable):
    value_type = float
    entity = TaxUnit
    label = "Relevant earnings for the CTC phase-in"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s24/#d",
        "https://uscode.house.gov/us/usc/t26/s32/#c-2",
        "https://uscode.house.gov/us/usc/t26/s164/#f",
        "https://uscode.house.gov/us/usc/t26/s933/",
    )

    def formula(tax_unit, period, parameters):
        ctc = parameters(period).gov.irs.credits.ctc

        # IRC 24(d)(1)(B)(i) defines earned income for the ACTC phase-in
        # as earned income "within the meaning of section 32", which per
        # IRC 32(c)(2)(A)(ii) is determined "with regard to the deduction
        # allowed to the taxpayer by section 164(f)" (half of SE tax).
        # Schedule 8812 line 18a takes it from the 8812 Earned Income
        # Worksheet, whose Medicaid waiver election is separate from the EITC's.
        earnings = tax_unit("actc_earned_income", period)
        # Section 24(d)(1)(B)(i) counts only earnings included in taxable
        # income. Without a positive section 933 amount, assume local pay.
        in_pr = tax_unit("has_home_in_puerto_rico_for_federal_credits", period)
        # Gross income can't be worked out for earlier years.
        modeled = period.start.year >= FIRST_MODELED_YEAR
        # Entered earned income already leaves exempt pay out (section
        # 32(c)(2)(A)). Beside it, families that left it blank hold zero,
        # which needs no cap.
        entered = has_input_for_period(
            tax_unit.simulation, "actc_earned_income", period
        ) or has_input_for_period(tax_unit.simulation, "eitc_earned_income", period)
        if modeled and in_pr.any() and not entered:
            exempt = tax_unit("puerto_rico_income", period)
            taxable = np.zeros_like(earnings)
            if (in_pr & (exempt > 0)).any():
                person = tax_unit.members
                # Here too, people who left gross income blank beside an entry
                # hold zero, so take the higher amount for each person.
                gross = max_(
                    own_gross_income(person, period, parameters),
                    person("irs_gross_income", period),
                )
                # Waiver pay that a filer elects to count isn't in gross income.
                elected = person("excluded_medicaid_waiver_payments", period) - person(
                    "actc_excluded_medicaid_waiver_payments", period
                )
                gross = tax_unit.sum(
                    (gross + elected) * on_federal_return(person, period)
                )
                # Section 32(c)(2)(A) counts only earnings in gross income.
                gross = max_(earnings, gross)
                taxable = where(exempt > 0, max_(0, gross - exempt), 0)
            # Keep the precision that families elsewhere have on their own.
            capped = min_(earnings, taxable).astype(earnings.dtype)
            earnings = where(in_pr, capped, earnings)
        earnings_over_threshold = max_(0, earnings - ctc.refundable.phase_in.threshold)
        return earnings_over_threshold * ctc.refundable.phase_in.rate
