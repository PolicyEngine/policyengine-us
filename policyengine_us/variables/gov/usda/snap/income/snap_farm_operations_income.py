from policyengine_us.model_api import *


class snap_farm_operations_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP farm operations income"
    documentation = (
        "This person's monthly net income from active farming as SNAP figures it, "
        "negative for a loss. Enter the state's own figure here if it can be had. If "
        "this is left blank, the model uses Schedule F net profit or loss "
        "(farm_operations_income) divided by 12, which can be far off. SNAP disallows "
        "depreciation, which Schedule F deducts. It also takes off payments on the "
        "principal of the purchase price of farm property and equipment, which "
        "Schedule F doesn't deduct, in AK, CA, CO, CT, FL, GA, HI, IA, ID, IL, IN, KY, "
        "ME, MI, MO, MS, MT, NC, ND, NE, NH, NJ, NM, NV, OH, PA, RI, SD, UT, VA, WA, "
        "WI, WV and WY. AL, DE, OK, OR and SC take a fixed share off the farm's gross "
        "receipts instead, so Schedule F profit is the wrong base there. "
        "snap_counted_farm_profit and snap_farm_loss_status say how a profit and a "
        "loss count."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#d-9",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(b)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(b)(2)(iii)",
    )
    unit = USD

    def formula(person, period, parameters):
        # Schedule F profit is already net of costs, so skip the state's flat
        # expense deduction.
        return person("farm_operations_income", period)
