from policyengine_us.model_api import *


class ct_ssp_monthly_mortgage_obligation(Variable):
    value_type = float
    entity = Person
    label = "Monthly mortgage principal and interest owed for Connecticut SSP"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    # A reported zero means the person owes nothing for the month.
    default_value = -1
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm4--treatment-of-assets-standards-and-assistance/4520_15.doc?rev=f8ceadf9f42c442dba1683b42b5bbfbc"
