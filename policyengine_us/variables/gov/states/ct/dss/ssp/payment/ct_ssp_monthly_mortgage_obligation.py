from policyengine_us.model_api import *


class ct_ssp_monthly_mortgage_obligation(Variable):
    value_type = float
    entity = Person
    label = "Monthly mortgage principal and interest owed for Connecticut SSP"
    unit = USD
    documentation = (
        "Enter the amount for one month. An amount entered for a year counts "
        "in full in each month. Zero means the person owes nothing, and the "
        "default of -1 means no report. A report also says that spouses who "
        "live with others know their own shares of the rent and mortgage. Without a monthly report, "
        "spouses at home that month share the annual mortgage payment. If "
        "only one spouse is home, that spouse gets the full monthly share."
    )
    definition_period = MONTH
    # A yearly entry holds for each month and is not divided by twelve.
    quantity_type = STOCK
    defined_for = StateCode.CT
    # A reported zero means the person owes nothing for the month.
    default_value = -1
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm4--treatment-of-assets-standards-and-assistance/4520_15.doc?rev=f8ceadf9f42c442dba1683b42b5bbfbc"
