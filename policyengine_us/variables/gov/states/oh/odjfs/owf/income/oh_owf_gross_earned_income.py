from policyengine_us.model_api import *


def drop_cents(amount):
    """Drop the cents, but keep a whole dollar that is only short by float error.

    A yearly amount in cents falls at least a twelfth of a cent short of a whole
    dollar a month. A gap under half of that, or of one float32 step, is storage
    error. From $4,096 a month for yearly amounts in cents, and $65,536 for monthly
    amounts in cents, float32 cannot always tell a missing cent from storage error,
    and the amount can count as the next whole dollar.
    """
    amount = amount.astype(np.float64)
    nearest = np.round(amount)
    float_step = np.spacing(np.abs(nearest).astype(np.float32))
    tolerance = np.maximum(0.01 / MONTHS_IN_YEAR / 2, float_step)
    return where(np.abs(amount - nearest) <= tolerance, nearest, np.trunc(amount))


class oh_owf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Ohio OWF gross earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OH
    # Paragraphs (E)(1) and (E)(2)
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20"
    documentation = (
        "Gross earned income in whole dollars. The model takes income as already "
        "converted to a monthly amount."
    )

    def formula(person, period, parameters):
        gross = person("tanf_gross_earned_income", period)
        # Drop the cents for each person before any disregard.
        return drop_cents(gross)
