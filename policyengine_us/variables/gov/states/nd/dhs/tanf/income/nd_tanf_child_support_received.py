from policyengine_us.model_api import *


class nd_tanf_child_support_received(Variable):
    value_type = float
    entity = Person
    label = "Child support received for North Dakota TANF"
    documentation = (
        "Child support for the month. It is the income of the child it is for, so "
        "enter each child's support for that child. What is entered for a person on "
        "SSI stays out, and what is entered for a caretaker without SSI counts. "
        "Support for a child who lives elsewhere is the income of the person who "
        "receives it, so enter it for that person. Enter "
        "actual receipts when known. Otherwise it is the monthly share of annual "
        "child support. "
        "An entry for one person sets everybody without an "
        "entry to 0, so enter it for each person in the run. "
        "It counts from April 2026 unless nd_tanf_excluded_child_support covers "
        "it. Before then the model leaves out all child support. For those months "
        "enter what the family got directly as financial_assistance instead."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=35",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_20_15_02.htm",
    )

    def formula(person, period, parameters):
        return max_(person("child_support_received", period), 0)
