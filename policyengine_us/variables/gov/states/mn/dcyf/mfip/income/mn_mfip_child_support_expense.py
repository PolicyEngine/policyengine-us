from policyengine_us.model_api import *


class mn_mfip_child_support_expense(Variable):
    value_type = float
    entity = Person
    label = "Court-ordered child support paid in the month for Minnesota MFIP"
    documentation = (
        "Support paid for children outside the household. By default, the "
        "monthly share of yearly child support expense. An entry for one person "
        "sets everybody without an entry to 0, so enter it for each payer in the "
        "run. The deduction also covers spousal support, which isn't modeled. "
        "Before October 2015 it depended on whether the payer had petitioned to "
        "change the order, so the model deducts nothing by default."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.16",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_001833",
    )

    def formula(person, period, parameters):
        return person.filled_array(0)

    def formula_2015_10_01(person, period, parameters):
        return max_(person("child_support_expense", period), 0)
