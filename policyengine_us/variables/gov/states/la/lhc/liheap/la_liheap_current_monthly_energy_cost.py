from policyengine_us.model_api import *


class la_liheap_current_monthly_energy_cost(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    default_value = -1
    label = "Current monthly total energy cost for the Louisiana LIHEAP matrix"
    documentation = (
        "Enter the current month's cost after any applicable utility allowance, "
        "including energy costs in rent. Zero is a reported cost, and in "
        "subsidized housing it means no award. One amount counts for the "
        "heating and the cooling award of the year, so enter it only if it "
        "holds for every application in that year. Otherwise leave it blank to "
        "estimate the burden from annual costs. The burden divides this cost by "
        "liheap_recent_monthly_income, or by a twelfth of annual income if that "
        "is blank."
    )
    reference = "https://www.lhc.la.gov/hubfs/Document%20Libraries/Energy%20Assistance/Louisiana%20LIHEAP%20Service%20Delivery%20Guide%20-%20FINAL%20-%20Effective%20April%201%2c%202026.pdf#page=48"
