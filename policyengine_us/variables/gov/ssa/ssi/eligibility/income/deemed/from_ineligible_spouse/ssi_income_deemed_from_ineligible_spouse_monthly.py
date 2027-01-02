from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._ssi_monthly_spousal_deeming import (
    payment_spouse_income,
    ssi_spouse_deemed_income,
)


class ssi_income_deemed_from_ineligible_spouse_monthly(Variable):
    value_type = float
    entity = Person
    label = "Monthly SSI income deemed from an ineligible spouse"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.420",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1163.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320150",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320400",
        "https://secure.ssa.gov/poms.nsf/lnx/0502005005",
    )
    documentation = (
        "Monthly combined countable income less the claimant's own countable "
        "income when spousal deeming applies. Both budgets include the "
        "claimant's in-kind support before applying one general exclusion. "
        "Supplied legacy annual deemed income takes precedence. With all twelve "
        "spouse wages entered, current income tests eligibility. Continuing "
        "payments use wages two months earlier. January and February use last "
        "November and December respectively. A prior annual total can supply "
        "one missing prior wage, otherwise January replaces an unknown wage. "
        "Federal eligibility restarts the payment cycle. From April 2005, "
        "the second and third payments exclude deemed income that ended "
        "in the first month."
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_income_deemed_from_ineligible_spouse"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        current = income_deemed_from_ineligible_spouse(
            person,
            period,
            parameters,
            person("ssi_in_kind_support_and_maintenance_monthly", period),
        )
        return payment_spouse_income(person, period, parameters, current)


def income_deemed_from_ineligible_spouse(person, period, parameters, in_kind_support):
    """A month's deemed income, given the claimant's in-kind support (ISM).

    Medicaid passes the ISM that the state's own rule counts.
    """
    # Each month takes its own deeming status and the spouse's income
    # that remains after that month's allocations for ineligible children.
    return ssi_spouse_deemed_income(
        person, period, parameters, in_kind_support=in_kind_support
    )
