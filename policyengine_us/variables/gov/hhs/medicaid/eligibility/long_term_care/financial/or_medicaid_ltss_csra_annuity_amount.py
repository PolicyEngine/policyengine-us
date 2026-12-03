from policyengine_us.model_api import *


class or_medicaid_ltss_csra_annuity_amount(Variable):
    value_type = float
    entity = Person
    label = "Oregon Medicaid LTSS annuity-based CSRA amount"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Qualifying cost of a single-premium immediate commercial annuity "
        "needed to raise the community spouse's income to the monthly "
        "maintenance needs allowance under OAR 461-160-0580(2)(c)(D) and "
        "(2)(f)(D). When greater than the ordinary snapshot-based community "
        "spouse resource allowance, Oregon uses this annuity amount as the "
        "CSRA."
    )
    reference = (
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=329896",
    )
