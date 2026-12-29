from policyengine_us.model_api import *


def set_missing_pay_months(holder, period, array):
    """A yearly placeholder supplies no monthly observations.

    Dispatch separately so a previous month's input never fills a gap.
    A custom handler also prevents carryover across rows in mixed inputs.
    """
    for month in period.get_subperiods(MONTH):
        set_input_dispatch_by_period(holder, month, holder.default_array())


class monthly_employment_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    # Keep the yearly missing value from being divided by twelve.
    quantity_type = STOCK
    set_input = set_missing_pay_months
    default_value = -1
    label = "Wages received in the month"
    documentation = (
        "Keep actual annual employment_income unchanged. For each person "
        "with varying pay, enter all twelve months including zeros for both "
        "wages and unemployment pay if received. For full months of regular "
        "pay use weekly pay × 4.3 ($480 × 4.3 = $2,064) or fortnightly pay "
        "× 2.15 instead of counting individual paydays, subject to state "
        "averaging under 7 CFR 273.10(c)(2)(i) and (3). SNAP checks each "
        "person's sources separately. Missing months (-1) or a converted "
        "total more than $1 from the annual amount trigger annual averaging."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(3)",
    )
